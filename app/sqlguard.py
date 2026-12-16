#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SQL 安全网关
================
大模型生成的 SQL 不可信，执行前必须经过四道校验：

1. 形态校验：必须是单条 SELECT / WITH 查询，去掉 Markdown 代码块与注释；
2. 关键字黑名单：拦截一切写操作、DDL、系统命令；
3. 函数黑名单：拦截文件读取、外部数据源、网络访问类函数（防止 SSRF / 任意文件读取）；
4. 表名白名单：只允许访问语义层登记过的表与视图（二次 AST 校验，防止绕过）。

最后自动补 LIMIT，保证任何查询都不会把百万行明细拉回应用层。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp


class SQLGuardError(Exception):
    """SQL 未通过安全校验。"""


FORBIDDEN_KEYWORDS = [
    "insert", "update", "delete", "drop", "alter", "create", "replace",
    "attach", "detach", "copy", "export", "import", "pragma", "call",
    "install", "load", "unload", "truncate", "vacuum", "set", "reset",
    "begin", "commit", "rollback", "grant", "revoke", "use", "describe",
]
FORBIDDEN_FUNC = re.compile(
    r"\b(read_csv|read_csv_auto|read_parquet|read_json|read_json_auto|parquet_scan|"
    r"csv_scan|sniff_csv|glob|httpfs|url|sqlite_scan|sqlite_attach|postgres_scan|"
    r"mysql_scan|iceberg_scan|delta_scan|duckdb_|shell|system)\b",
    re.I,
)
COMMENT_RE = re.compile(r"(--[^\n]*)|(/\*.*?\*/)", re.S)
CODE_FENCE_RE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$", re.M)


@dataclass
class GuardResult:
    sql: str
    tables: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    limit_applied: bool = False


def _strip_noise(raw: str) -> str:
    sql = (raw or "").strip()
    sql = CODE_FENCE_RE.sub("", sql).strip()
    # 去掉模型可能加的解释性前缀
    m = re.search(r"\b(with|select)\b", sql, re.I)
    if m and m.start() > 0:
        sql = sql[m.start():]
    sql = COMMENT_RE.sub(" ", sql).strip()
    # 去掉句尾分号
    sql = sql.rstrip(";").strip()
    return sql


def _extract_tables_regex(sql: str) -> list[str]:
    names = re.findall(r"\b(?:from|join)\s+([a-zA-Z_][\w\.]*)", sql, re.I)
    return [n.split(".")[-1].lower() for n in names]


def validate_sql(raw: str, allowed_tables: set[str], max_rows: int = 2000) -> GuardResult:
    sql = _strip_noise(raw)
    warnings: list[str] = []

    if not sql:
        raise SQLGuardError("模型未返回 SQL")
    if ";" in sql:
        raise SQLGuardError("检测到多条语句（含分号），拒绝执行")
    if not re.match(r"^(with|select)\b", sql, re.I):
        raise SQLGuardError("只允许执行 SELECT / WITH 查询")

    lowered = sql.lower()
    for kw in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{kw}\b", lowered):
            raise SQLGuardError(f"检测到危险关键字：{kw}，拒绝执行")
    hit = FORBIDDEN_FUNC.search(sql)
    if hit:
        raise SQLGuardError(f"检测到受限函数：{hit.group(0)}，拒绝执行")

    # ---- AST 级校验（优先） ----
    tables: list[str] = []
    parsed = False
    try:
        statements = sqlglot.parse(sql, read="duckdb")
        statements = [s for s in statements if s is not None]
        if len(statements) != 1:
            raise SQLGuardError("只允许单条查询语句")
        tree = statements[0]
        if not isinstance(tree, (exp.Select, exp.Union, exp.Subquery)):
            raise SQLGuardError(f"不支持的语句类型：{type(tree).__name__}")
        cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
        for t in tree.find_all(exp.Table):
            name = (t.name or "").lower()
            if name and name not in cte_names:
                tables.append(name)
        parsed = True
    except SQLGuardError:
        raise
    except Exception:
        # sqlglot 无法解析时退化为正则抽取，仍执行白名单校验
        tables = _extract_tables_regex(sql)
        warnings.append("SQL 解析器未能完全解析，已降级为正则校验")

    unknown = sorted({t for t in tables if t not in allowed_tables})
    if unknown:
        raise SQLGuardError(f"访问了未授权的表：{', '.join(unknown)}")
    if not tables:
        raise SQLGuardError("未能识别查询的数据表")

    # ---- 行数限制 ----
    limit_applied = False
    if not re.search(r"\blimit\s+\d+", lowered):
        sql = f"SELECT * FROM (\n{sql}\n) AS _t LIMIT {max_rows}"
        limit_applied = True
    elif parsed:
        try:
            tree = sqlglot.parse_one(sql, read="duckdb")
            limit = tree.args.get("limit")
            if limit is not None:
                lit = limit.expression
                if isinstance(lit, exp.Literal):
                    try:
                        if int(lit.this) > max_rows:
                            lit.replace(exp.Literal.number(max_rows))
                            sql = tree.sql(dialect="duckdb")
                            limit_applied = True
                    except (TypeError, ValueError):
                        pass
        except Exception:
            pass

    return GuardResult(sql=sql, tables=sorted(set(tables)),
                       warnings=warnings, limit_applied=limit_applied)

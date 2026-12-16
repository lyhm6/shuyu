#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 eval/benchmark.jsonl：结构、覆盖度、可执行性与返回行数。

用法：
    /Users/xirunzhao/Desktop/大数据期末作业/.venv/bin/python eval/validate_benchmark.py
"""
from __future__ import annotations

import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "eval" / "benchmark.jsonl"
DB = ROOT / "shuyu.duckdb"
REPORT = ROOT / "eval" / "benchmark_validation.json"

TYPES = {"trend", "ranking", "comparison", "ratio", "distribution", "detail", "multi-table", "window"}
MIN_COUNT = {"trend": 6, "ranking": 6, "comparison": 6, "ratio": 6,
             "distribution": 5, "detail": 3, "multi-table": 8, "window": 5}
DIFFS = {"easy", "medium", "hard"}
FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|DETACH|COPY|PRAGMA|"
    r"QUALIFY|GROUP\s+BY\s+ALL|FILTER\s*\(\s*WHERE)\b",
    re.I,
)


def main() -> int:
    items: list[dict] = []
    with BENCH.open(encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                print(f"[FAIL] 第 {lineno} 行不是合法 JSON：{exc}")
                return 1

    errors: list[str] = []
    if len(items) != 45:
        errors.append(f"题目数量应为 45，实际 {len(items)}")
    ids = [x.get("id") for x in items]
    if len(set(ids)) != len(ids):
        errors.append("id 存在重复")
    if sorted(ids) != list(range(1, 46)):
        errors.append("id 应连续覆盖 1..45")

    for x in items:
        for key in ("id", "q", "sql", "tables", "type", "difficulty"):
            if key not in x:
                errors.append(f"id={x.get('id')} 缺少字段 {key}")
        if x.get("type") not in TYPES:
            errors.append(f"id={x.get('id')} type 非法：{x.get('type')}")
        if x.get("difficulty") not in DIFFS:
            errors.append(f"id={x.get('id')} difficulty 非法：{x.get('difficulty')}")
        if not isinstance(x.get("tables"), list) or not x.get("tables"):
            errors.append(f"id={x.get('id')} tables 必须是非空数组")
        sql = str(x.get("sql", ""))
        if not re.match(r"^\s*(SELECT|WITH)\b", sql, re.I):
            errors.append(f"id={x.get('id')} SQL 不是 SELECT/WITH 开头")
        if FORBIDDEN.search(sql):
            errors.append(f"id={x.get('id')} SQL 含禁用写法")
        if x.get("type") == "multi-table" and len(x.get("tables", [])) < 2:
            errors.append(f"id={x.get('id')} multi-table 题未列出至少 2 张表")
        if x.get("type") == "multi-table" and not re.search(r"\bJOIN\b", sql, re.I):
            errors.append(f"id={x.get('id')} multi-table 题缺少显式 JOIN")
        uses_orders = bool(re.search(r"\b(orders|v_sales)\b", sql, re.I))
        uses_refunds = bool(re.search(r"\brefunds\b|refund_amount", sql, re.I))
        if uses_orders and not uses_refunds and "已完成" not in sql and x.get("type") in {
            "trend", "ranking", "comparison", "ratio", "distribution"
        }:
            # 订单/宽表类统计默认应过滤真实成交；退款、流量、审核类题目不受此限
            errors.append(f"id={x.get('id')} 成交类题目可能漏了 status='已完成'")

    type_cnt = Counter(x.get("type") for x in items)
    diff_cnt = Counter(x.get("difficulty") for x in items)
    for typ, need in MIN_COUNT.items():
        if type_cnt.get(typ, 0) < need:
            errors.append(f"type={typ} 至少 {need} 条，实际 {type_cnt.get(typ, 0)}")
    for diff in DIFFS:
        if not (13 <= diff_cnt.get(diff, 0) <= 17):
            errors.append(f"difficulty={diff} 应大致占 1/3（13-17 条），实际 {diff_cnt.get(diff, 0)}")

    print("=" * 92)
    print(f"benchmark 结构：{len(items)} 条 | type={dict(type_cnt)} | difficulty={dict(diff_cnt)}")
    print("=" * 92)

    con = duckdb.connect(str(DB), read_only=True)
    results = []
    failed = 0
    t_all = time.perf_counter()
    print(f"{'id':>3}  {'type':<13}{'diff':<8}{'rows':>5}{'ms':>8}  question")
    print("-" * 92)
    for x in items:
        t0 = time.perf_counter()
        try:
            cur = con.execute(x["sql"])
            rows = cur.fetchall()
            cols = [d[0] for d in (cur.description or [])]
            ms = round((time.perf_counter() - t0) * 1000, 1)
            ok = len(rows) >= 1 and len(cols) >= 1
            if not ok:
                failed += 1
                errors.append(f"id={x['id']} 返回 0 行或 0 列")
            results.append({
                "id": x["id"], "type": x["type"], "difficulty": x["difficulty"],
                "ok": ok, "rows": len(rows), "cols": cols,
                "elapsed_ms": ms, "error": None,
            })
            flag = "" if ok else "  <-- EMPTY"
            print(f"{x['id']:>3}  {x['type']:<13}{x['difficulty']:<8}{len(rows):>5}{ms:>8.1f}  {x['q'][:44]}{flag}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            ms = round((time.perf_counter() - t0) * 1000, 1)
            results.append({
                "id": x["id"], "type": x["type"], "difficulty": x["difficulty"],
                "ok": False, "rows": 0, "cols": [], "elapsed_ms": ms,
                "error": f"{type(exc).__name__}: {exc}",
            })
            errors.append(f"id={x['id']} 执行失败：{type(exc).__name__}: {exc}")
            print(f"{x['id']:>3}  {x['type']:<13}{x['difficulty']:<8}{'-':>5}{ms:>8.1f}  {x['q'][:36]}  <-- FAIL")
    total_ms = round((time.perf_counter() - t_all) * 1000, 1)

    print("-" * 92)
    print(f"可执行且有结果：{len(items) - failed}/{len(items)} | 总耗时 {total_ms:.1f} ms")
    if errors:
        print("\n[FAIL] 发现问题：")
        for e in errors:
            print("  -", e)
    else:
        print("[OK] 45 条全部通过：字段完整、覆盖度达标、SQL 可执行且返回至少 1 行。")

    REPORT.write_text(json.dumps({
        "total": len(items),
        "executable": len(items) - failed,
        "type_counts": dict(type_cnt),
        "difficulty_counts": dict(diff_cnt),
        "errors": errors,
        "results": results,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"明细已写入 {REPORT.relative_to(ROOT)}")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())

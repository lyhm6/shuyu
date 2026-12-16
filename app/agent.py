#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能体编排层（Agent Orchestrator）
=================================
一条自然语言问题，经过七个环节变成一个可交互的分析结果：

    意图识别 → 多轮改写 → Schema 检索 → SQL 生成 → 安全校验 → 执行/自愈 → 洞察生成

设计上刻意"分而治之"：每个环节只做一件事，输入输出都是结构化数据，
因此每一步都能单独评测、单独换模型、单独打日志。
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from typing import AsyncIterator

from .charts import build_visual
from .config import settings
from .db import QueryFailed, QueryTimeout, get_db
from .llm import LLMError, Usage, get_llm
from .prompts import (CLASSIFY_SYSTEM, INSIGHT_SYSTEM, REWRITE_SYSTEM,
                      SQL_REPAIR_SYSTEM, SQL_SYSTEM)
from .semantic import get_semantic
from .sqlguard import SQLGuardError, validate_sql

DEAL_WORDS = ["成交", "销售", "卖", "gmv", "营收", "订单", "客单价", "退款", "用户",
              "会员", "渠道", "品类", "品牌", "毛利", "转化", "流量", "活动", "大促",
              "月", "周", "年", "对比", "趋势", "排行", "最高", "最低", "多少", "哪些"]
META_WORDS = ["有哪些表", "哪些数据", "数据字典", "你会什么", "能做什么", "怎么用",
              "使用说明", "表结构", "字段", "介绍一下你", "帮助"]
CHAT_WORDS = ["你好", "hello", "hi", "谢谢", "感谢", "在吗", "你是谁"]


def _now_ms() -> int:
    return int(time.time() * 1000)


def _extract_json(text: str) -> dict:
    """从模型输出里稳健地抠出 JSON。"""
    t = text.strip()
    t = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", t).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    start, end = t.find("{"), t.rfind("}")
    if start >= 0 and end > start:
        frag = t[start:end + 1]
        try:
            return json.loads(frag)
        except json.JSONDecodeError:
            frag = re.sub(r",\s*}", "}", frag)
            try:
                return json.loads(frag)
            except json.JSONDecodeError:
                pass
    raise ValueError(f"模型未返回合法 JSON：{text[:160]}")


class DataAgent:
    def __init__(self, db=None, sem=None) -> None:
        self.llm = get_llm()
        self.db = db if db is not None else get_db()
        self.sem = sem if sem is not None else get_semantic()

    # ------------------------------------------------------------------
    async def classify(self, question: str, model: str | None = None) -> str:
        q = question.strip().lower()
        if any(w in q for w in META_WORDS):
            return "meta"
        if any(w in q for w in CHAT_WORDS) and len(q) <= 12:
            return "chitchat"
        if any(w in q for w in DEAL_WORDS):
            return "data"
        try:
            out = await self.llm.chat(
                [{"role": "system", "content": CLASSIFY_SYSTEM},
                 {"role": "user", "content": question}],
                temperature=0, max_tokens=8, model=model)
            out = out.strip().lower()
            if out.startswith("meta"):
                return "meta"
            if out.startswith("chitchat"):
                return "chitchat"
        except LLMError:
            pass
        return "data"

    # ------------------------------------------------------------------
    async def rewrite(self, question: str, history: list[dict], model: str | None = None) -> str:
        if not history:
            return question
        lines = []
        for h in history[-settings.MAX_HISTORY_TURNS:]:
            lines.append(f"用户：{h.get('question','')}")
            if h.get("sql"):
                lines.append(f"（上一轮 SQL：{h['sql'][:300]}）")
            if h.get("insight"):
                lines.append(f"助手结论：{h['insight'][:200]}")
        msg = "对话历史：\n" + "\n".join(lines) + f"\n\n最新问题：{question}\n\n改写结果："
        try:
            out = await self.llm.chat(
                [{"role": "system", "content": REWRITE_SYSTEM},
                 {"role": "user", "content": msg}],
                temperature=0, max_tokens=120, model=model)
            out = out.strip().strip('"“”')
            return out or question
        except LLMError:
            return question

    # ------------------------------------------------------------------
    def _sql_messages(self, question: str, n_tables: int | None = None,
                      n_fewshot: int | None = None
                      ) -> tuple[list[dict], list[str], list[dict]]:
        tables = self.sem.select_tables(question, n_tables or settings.MAX_SCHEMA_TABLES)
        metrics = self.sem.relevant_metrics(question, 6)
        examples = self.sem.retrieve_examples(question, n_fewshot or settings.MAX_FEWSHOT)

        schema = self.sem.schema_text(tables)
        metric_txt = self.sem.metric_text(metrics)
        ex_txt = "\n".join(f"问：{e['q']}\nSQL：{e['sql']}" for e in examples)

        user = f"""## 可用数据表 Schema
{schema}

## 业务指标口径（务必遵守）
{metric_txt}

## 全局规则
{self.sem.rule_text()}

## 相似问题参考（仅作写法参考）
{ex_txt}

## 用户问题
{question}

请只输出 JSON。"""
        return ([{"role": "system", "content": SQL_SYSTEM},
                 {"role": "user", "content": user}], tables, examples)

    # ------------------------------------------------------------------
    async def _generate_sql(self, question: str, usage: Usage, model: str | None = None,
                            n_tables: int | None = None, n_fewshot: int | None = None
                            ) -> tuple[dict, list[str], list[dict]]:
        messages, tables, examples = self._sql_messages(question, n_tables, n_fewshot)
        raw = await self.llm.chat(messages, temperature=settings.TEMP_SQL,
                                  json_mode=True, max_tokens=1200, usage=usage, model=model)
        obj = _extract_json(raw)
        if not obj.get("sql"):
            raise ValueError("模型输出缺少 sql 字段")
        return obj, tables, examples

    async def _revise(self, question: str, sql: str, usage: Usage,
                      model: str | None = None) -> dict | None:
        """极致档的额外自检：让模型对照问题复核 SQL，返回 None 表示无需修改。"""
        system = (
            "你是严格的 SQL 审稿人。对照用户问题检查这条 SQL 是否准确：字段是否选全、"
            "口径是否正确（成交类要 status='已完成'）、维度是否遗漏、时间范围是否合理。"
            '如果没问题，只输出 {"ok": true}；如果有问题，输出 {"sql": "修正后的完整 SQL"}。'
        )
        try:
            raw = await self.llm.chat(
                [{"role": "system", "content": system},
                 {"role": "user", "content": f"问题：{question}\n\nSQL：\n{sql}"}],
                temperature=0, json_mode=True, max_tokens=800, usage=usage, model=model)
            obj = _extract_json(raw)
            if obj.get("sql"):
                return obj
        except Exception:
            return None
        return None

    async def _repair(self, question: str, sql: str, error: str, usage: Usage,
                      model: str | None = None) -> dict:
        _, tables, _ = self._sql_messages(question)
        messages = [
            {"role": "system", "content": SQL_SYSTEM + "\n" + SQL_REPAIR_SYSTEM},
            {"role": "user", "content": f"## Schema\n{self.sem.schema_text(tables)}\n\n"
                                        f"## 用户问题\n{question}\n\n"
                                        f"## 执行失败的 SQL\n{sql}\n\n"
                                        f"## 数据库报错\n{error[:600]}\n\n请输出修正后的 JSON。"},
        ]
        raw = await self.llm.chat(messages, temperature=0, json_mode=True,
                                  max_tokens=1200, usage=usage, model=model)
        return _extract_json(raw)

    # ------------------------------------------------------------------
    async def run(self, question: str, history: list[dict] | None = None,
                  model: str | None = None, effort: str = "standard") -> AsyncIterator[dict]:
        history = history or []
        prof = settings.EFFORTS.get(effort) or settings.EFFORTS["standard"]
        if not model and prof.get("model"):
            model = prof["model"]
        usage = Usage()
        t_start = _now_ms()
        allowed = set(self.sem.tables.keys())

        intent = await self.classify(question, model)
        yield {"type": "intent", "intent": intent}

        if intent == "chitchat":
            async for chunk in self.llm.chat_stream(
                    [{"role": "system", "content":
                      "你是「数语」数据分析智能体的助手，可以自然地打招呼，并用一句话介绍："
                      "你能把中文问题直接变成 SQL、查询百万级电商数据、自动出图并给出洞察。"
                      "回答控制在 60 字内，语气专业友好。"},
                     {"role": "user", "content": question}], usage=usage, model=model):
                yield {"type": "insight_delta", "text": chunk}
            yield {"type": "done", "usage": usage.as_dict(), "total_ms": _now_ms() - t_start}
            return

        if intent == "meta":
            text = self._meta_answer()
            yield {"type": "markdown", "text": text}
            yield {"type": "done", "usage": usage.as_dict(), "total_ms": _now_ms() - t_start}
            return

        # ---- 1. 多轮改写 ----
        t0 = _now_ms()
        yield {"type": "stage", "name": "理解问题", "status": "running"}
        rewritten = await self.rewrite(question, history, model)
        yield {"type": "stage", "name": "理解问题", "status": "done",
               "ms": _now_ms() - t0, "detail": rewritten if rewritten != question else ""}
        if rewritten != question:
            yield {"type": "rewrite", "text": rewritten}

        # ---- 2. Schema 检索 + SQL 生成 ----
        t0 = _now_ms()
        yield {"type": "stage", "name": "生成 SQL", "status": "running"}
        obj, tables, examples = await self._generate_sql(
            rewritten, usage, model, prof["tables"], prof["fewshot"])
        yield {"type": "schema", "tables": tables,
               "examples": [e["q"] for e in examples]}

        # ---- 3. 校验 + 执行 + 自愈 ----
        attempt, errors = 0, []
        result, guard = None, None
        sql = obj.get("sql", "")
        while True:
            try:
                guard = validate_sql(sql, allowed, settings.MAX_ROWS)
                result = await asyncio.to_thread(self.db.execute, guard.sql)
                sql = guard.sql
                break
            except (SQLGuardError, QueryFailed, QueryTimeout, ValueError) as exc:
                errors.append(str(exc))
                attempt += 1
                if attempt > prof["repair"]:
                    yield {"type": "stage", "name": "生成 SQL", "status": "error",
                           "detail": str(exc)}
                    yield {"type": "error", "message": f"SQL 执行失败：{exc}", "sql": sql}
                    yield {"type": "done", "usage": usage.as_dict(),
                           "total_ms": _now_ms() - t_start, "ok": False}
                    return
                yield {"type": "stage", "name": f"自动纠错 #{attempt}", "status": "running",
                       "detail": str(exc)[:120]}
                obj = await self._repair(rewritten, sql, str(exc), usage, model)
                sql = obj.get("sql", sql)

        # 极致档：执行前再让模型自己复核一遍 SQL
        if prof.get("review") and result is not None:
            revised = await self._revise(rewritten, sql, usage, model)
            if revised and revised.get("sql"):
                try:
                    g2 = validate_sql(revised["sql"], allowed, settings.MAX_ROWS)
                    r2 = await asyncio.to_thread(self.db.execute, g2.sql)
                    sql, guard, result = g2.sql, g2, r2
                    yield {"type": "stage", "name": "自检复核", "status": "done",
                           "detail": "审稿模型修改了 SQL 并重新执行"}
                except Exception:
                    pass
            else:
                yield {"type": "stage", "name": "自检复核", "status": "done",
                       "detail": "审稿模型确认无需修改"}

        detail = f"白名单表：{', '.join(guard.tables)}" if guard else ""
        if attempt:
            detail += f" · 自动纠错 {attempt} 次"
        yield {"type": "stage", "name": "生成 SQL", "status": "done",
               "ms": _now_ms() - t0, "detail": detail}
        yield {"type": "sql", "sql": sql, "title": obj.get("title", ""),
               "explain": obj.get("explain", ""), "attempts": attempt,
               "warnings": guard.warnings if guard else []}

        # ---- 4. 结果与可视化 ----
        if result["row_count"] == 0:
            yield {"type": "result", **{k: result[k] for k in
                                         ("columns", "rows", "row_count", "elapsed_ms")}}
            yield {"type": "visual", "visual": {"type": "empty", "option": None}}
            yield {"type": "insight_delta", "text": "没有查到符合条件的数据。"}
            yield {"type": "done", "usage": usage.as_dict(), "total_ms": _now_ms() - t_start}
            return

        visual = build_visual(result["columns"], result["rows"],
                              obj.get("chart", ""), rewritten)
        preview_rows = result["rows"][:settings.MAX_ROWS]
        yield {"type": "result", "columns": result["columns"], "rows": preview_rows,
               "row_count": result["row_count"], "elapsed_ms": result["elapsed_ms"]}
        yield {"type": "visual", "visual": visual}

        # ---- 5. 洞察（流式） ----
        t0 = _now_ms()
        yield {"type": "stage", "name": "撰写洞察", "status": "running"}
        prompt = self._insight_prompt(rewritten, sql, result)
        MARKER = "<<<FOLLOWUPS>>>"
        pending, qbuf, in_follow = "", "", False
        try:
            async for chunk in self.llm.chat_stream(
                    [{"role": "system", "content": INSIGHT_SYSTEM},
                     {"role": "user", "content": prompt}],
                    temperature=settings.TEMP_TEXT, max_tokens=700, usage=usage, model=model):
                if in_follow:
                    qbuf += chunk
                    continue
                pending += chunk
                if MARKER in pending:
                    head, tail = pending.split(MARKER, 1)
                    if head:
                        yield {"type": "insight_delta", "text": head}
                    qbuf, pending, in_follow = tail, "", True
                    continue
                if len(pending) > len(MARKER):
                    cut = len(pending) - len(MARKER)
                    yield {"type": "insight_delta", "text": pending[:cut]}
                    pending = pending[cut:]
            if pending and not in_follow:
                yield {"type": "insight_delta", "text": pending}
        except LLMError as exc:
            yield {"type": "error", "message": f"洞察生成失败：{exc}"}

        followups = self._parse_followups(qbuf)
        if followups:
            yield {"type": "followups", "items": followups}
        yield {"type": "stage", "name": "撰写洞察", "status": "done", "ms": _now_ms() - t0}
        yield {"type": "done", "usage": usage.as_dict(), "total_ms": _now_ms() - t_start}

    # ------------------------------------------------------------------
    def _insight_prompt(self, question: str, sql: str, result: dict) -> str:
        cols = result["columns"]
        rows = result["rows"]
        head = rows[:15]
        table = " | ".join(str(c) for c in cols) + "\n"
        table += "\n".join(" | ".join(str(v) for v in r) for r in head)
        extra = f"\n（共 {result['row_count']} 行，仅展示前 {len(head)} 行）" if len(rows) > 15 else ""
        return (f"用户问题：{question}\n\n执行的 SQL：\n{sql}\n\n"
                f"查询结果：\n{table}{extra}\n\n请按要求的格式输出洞察与追问。")

    @staticmethod
    def _parse_followups(raw: str) -> list[str]:
        if not raw:
            return []
        m = re.search(r"\[.*\]", raw, re.S)
        if not m:
            return []
        try:
            arr = json.loads(m.group(0))
            return [str(x) for x in arr][:3]
        except json.JSONDecodeError:
            return []

    # ------------------------------------------------------------------
    def _meta_answer(self) -> str:
        stats = self.db.overview()
        rows = f"{stats['total_rows'] / 10000:.0f} 万"
        return f"""### 我能做什么

我是一个**自然语言数据分析智能体**：你把问题用中文说出来，我负责把它变成 SQL、
在数据库里跑出结果、自动选择最合适的图表，并用业务语言告诉你结论。

### 底层数据（云途商城 2024 年经营明细，共 {rows} 行）

{self.sem.catalog_text()}

### 试试这样问我

- 2024 年每个月的成交额趋势
- 各品类成交额排名前五
- 618 和双 11 哪个卖得好
- 不同会员等级的客单价对比
- 各渠道的转化率谁最高
- 退款率最高的品类是哪个

### 工作方式

每次回答都会把「改写后的问题 → 生成的 SQL → 执行结果 → 可视化」全程展示给你，
所有 SQL 都经过只读白名单校验，只会查询、不会改动数据。
"""


_agent: DataAgent | None = None


def get_agent() -> DataAgent:
    global _agent
    if _agent is None:
        _agent = DataAgent()
    return _agent

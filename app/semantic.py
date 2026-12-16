#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
语义层（Semantic Layer）
=======================
把数据库的物理结构翻译成「大模型能看懂、能检索」的知识库，解决 NL2SQL 的三大
落地难题：

1. 表太多、字段太多 → 用 BM25 检索做 Schema 裁剪，只注入相关表；
2. 业务口径不统一（GMV 算不算退款？客单价怎么算？）→ 注入指标口径字典；
3. 自然语言与字段名对不上 → 别名词典 + 同义扩展 + Few-shot 示例检索。

检索采用轻量级 BM25（中文按字 + 二元组切分），无外部依赖、毫秒级返回。
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Iterable

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# 口语 → 业务术语 的同义扩展表（提升检索召回）
SYNONYM_EXPAND = {
    "卖": "成交 gmv 销售", "赚": "毛利 利润", "钱": "金额 gmv", "营收": "gmv 成交额",
    "多少": "统计 汇总", "最好": "最高 top", "最差": "最低", "排行": "top 排名",
    "top": "最高 排名", "前几": "top 排名", "老用户": "复购 老客", "新用户": "新客 首单",
    "男女": "性别", "年纪": "年龄", "省份": "地区 province", "城市": "city",
    "退货": "退款", "售后": "退款", "打折": "折扣 优惠", "优惠券": "coupon",
    "大促": "活动 campaign", "双十一": "双11 大促", "618": "618大促",
    "流量": "uv pv 访客", "转化": "转化率 cvr", "人均": "arpu 客单价",
    "趋势": "按月 时间序列", "对比": "比较 环比", "增长": "环比 增长率",
    "会员": "member_level 等级", "渠道": "channel", "品类": "category 类目",
    "件": "quantity 销量", "单": "订单 orders",
}

STOPWORDS = set("的了吗呢吧啊是在和与及或我你他她它这那个哪些多少怎么样如何请问一下帮看看")


def tokenize(text: str) -> list[str]:
    """中文按字 + 二元组，英文按单词切分，够用且无需分词模型。"""
    text = (text or "").lower()
    toks: list[str] = re.findall(r"[a-z0-9_]+", text)
    for seg in re.findall(r"[\u4e00-\u9fff]+", text):
        toks.append(seg)
        if len(seg) > 1:
            toks.extend(seg[i:i + 2] for i in range(len(seg) - 1))
        toks.extend(seg)
    return [t for t in toks if t not in STOPWORDS]


def expand(question: str) -> str:
    extra = []
    for k, v in SYNONYM_EXPAND.items():
        if k in question:
            extra.append(v)
    return question + " " + " ".join(extra)


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = docs
        self.N = len(docs)
        self.avgdl = sum(len(d) for d in docs) / max(1, self.N)
        df: Counter = Counter()
        for d in docs:
            df.update(set(d))
        self.idf = {t: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for t, n in df.items()}
        self.tf = [Counter(d) for d in docs]

    def score(self, query_tokens: list[str]) -> list[float]:
        out = []
        for i in range(self.N):
            s = 0.0
            dl = len(self.docs[i])
            for t in query_tokens:
                if t not in self.idf:
                    continue
                f = self.tf[i][t]
                if not f:
                    continue
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / max(1, self.avgdl)))
            out.append(s)
        return out


class SemanticLayer:
    def __init__(self, path: Path | None = None):
        self.meta = json.loads((path or DATA_DIR / "semantic.json").read_text(encoding="utf-8"))
        self.tables: dict = self.meta["tables"]
        self.metrics: dict = self.meta["metrics"]
        self.examples: list = self.meta["examples"]
        self.rules: list = self.meta["rules"]

        self._table_docs, self._table_names = [], []
        for name, info in self.tables.items():
            cols = " ".join(f"{c}:{d}" for c, d in info.get("columns", {}).items())
            doc = f"{name} {info['cn']} {info.get('desc','')} " \
                  f"{' '.join(info.get('synonyms', []))} {cols}"
            self._table_docs.append(tokenize(doc))
            self._table_names.append(name)
        self._table_bm25 = BM25(self._table_docs)

        self._ex_bm25 = BM25([tokenize(e["q"] + " " + e["sql"][:200]) for e in self.examples])
        self._metric_bm25 = BM25([tokenize(f"{k} {v}") for k, v in self.metrics.items()])

        self._row_index = {}
        for name, info in self.tables.items():
            self._row_index[name] = info.get("rows")

    # ------------------------------------------------------------------
    def table_stats(self) -> dict:
        return {n: {"cn": i["cn"], "rows": i.get("rows"), "desc": i.get("desc", "")[:120]}
                for n, i in self.tables.items()}

    def select_tables(self, question: str, max_tables: int = 4) -> list[str]:
        q = expand(question)
        scores = self._table_bm25.score(tokenize(q))
        ranked = sorted(zip(self._table_names, scores), key=lambda x: -x[1])
        picked = [n for n, s in ranked if s > 0][:max_tables]

        # 规则兜底：任何成交类问题都离不开订单表
        deal_words = ["成交", "销售", "gmv", "订单", "客单价", "买家", "购买", "营收", "卖"]
        if any(w in question.lower() for w in deal_words):
            if "orders" not in picked:
                picked.append("orders")
            if any(w in question for w in ["品类", "品牌", "会员", "性别", "年龄", "毛利", "成本"]):
                if "v_sales" not in picked:
                    picked.append("v_sales")
        if not picked:
            picked = ["v_sales", "traffic_daily"]
        # 去重保序、截断
        seen, out = set(), []
        for n in picked:
            if n not in seen:
                seen.add(n)
                out.append(n)
        return out[:max(max_tables, 2)]

    def retrieve_examples(self, question: str, k: int = 3) -> list[dict]:
        q = expand(question)
        scores = self._ex_bm25.score(tokenize(q))
        idx = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        return [{"q": self.examples[i]["q"], "sql": self.examples[i]["sql"],
                 "score": round(scores[i], 3)} for i in idx if scores[i] > 0]

    def relevant_metrics(self, question: str, k: int = 5) -> list[str]:
        scores = self._metric_bm25.score(tokenize(expand(question)))
        idx = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        names = list(self.metrics)
        return [names[i] for i in idx]

    # ------------------------------------------------------------------
    def schema_text(self, tables: Iterable[str]) -> str:
        """把选中表渲染成紧凑但完整的 Schema 文本（含行数、口径、示例值）。"""
        lines = []
        for t in tables:
            info = self.tables.get(t)
            if not info:
                continue
            lines.append(f"### 表 {t}（{info['cn']}，{info.get('rows', '?')} 行）")
            lines.append(info.get("desc", ""))
            for c, d in info.get("columns", {}).items():
                lines.append(f"  - {c}: {d}")
            lines.append("")
        return "\n".join(lines).strip()

    def metric_text(self, names: Iterable[str] | None = None) -> str:
        items = [(k, v) for k, v in self.metrics.items() if names is None or k in names]
        return "\n".join(f"- {k}：{v}" for k, v in items)

    def rule_text(self) -> str:
        return "\n".join(f"- {r}" for r in self.rules)

    def catalog_text(self) -> str:
        lines = ["| 表名 | 中文名 | 行数 | 说明 |", "|---|---|---|---|"]
        for n, i in self.tables.items():
            rows = i.get('rows') or 0
            lines.append(f"| {n} | {i['cn']} | {rows:,} | {i.get('desc','')[:60]} |")
        return "\n".join(lines)

    def all_column_names(self) -> set[str]:
        cols = set()
        for info in self.tables.values():
            cols.update(info.get("columns", {}).keys())
        return cols


_layer: SemanticLayer | None = None


def get_semantic() -> SemanticLayer:
    global _layer
    if _layer is None:
        _layer = SemanticLayer()
    return _layer

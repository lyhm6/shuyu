#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
可视化决策器
=============
把「SQL 结果集」翻译成前端可直接渲染的 ECharts 配置。

策略 = 数据形态启发式（主）+ 大模型建议（辅）：
    单行数值        → KPI 指标卡
    时间列 + 数值    → 折线图（多分类时自动多序列）
    分类 + 数值      → 柱状图（行数少且问占比时用饼/环图）
    两个数值列      → 散点图
    其余            → 表格
模型给出的建议只在「与数据形态相容」时采纳，避免出现「饼图画 200 个品类」这类错误。
"""
from __future__ import annotations

import re
from typing import Any

TIME_PAT = re.compile(
    r"(date|time|ym|month|mon|year|day|hour|week|weekday|stat_date|期间|月份|日期)$", re.I)
DATE_VALUE = re.compile(r"^\d{4}-\d{2}(-\d{2})?([ T]\d{2}:\d{2}(:\d{2})?)?$")
NUMERIC_HINTS = ("gmv", "amount", "cnt", "count", "orders", "users", "buyers", "uv", "pv",
                 "rate", "pct", "ratio", "aov", "arpu", "avg", "sum", "revenue", "qty",
                 "units", "budget", "units", "value", "margin", "price", "rows")

# 低饱和、偏冷的专业配色：主色 + 一组收敛的辅助色
PALETTE = ["#1F5FE0", "#0E8C7A", "#B4762A", "#A64B4B", "#5B54B8",
           "#2F7E96", "#7A6234", "#5C6B7A", "#8C6BAE", "#3F7A52"]


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _col_kind(name: str, values: list) -> str:
    vals = [v for v in values if v is not None]
    if not vals:
        return "empty"
    # 时间列优先判定：hour / month / ym 这类列本身就是数值（如 0-23），
    # 若先做数值判定会被误当成度量，画出散点图。
    if TIME_PAT.search(name):
        return "time"
    if all(_is_num(v) for v in vals):
        return "num"
    if all(isinstance(v, str) for v in vals) and all(DATE_VALUE.match(v) for v in vals):
        return "time"
    return "cat"


def _unit_of(col: str) -> str:
    c = (col or "").lower()
    if "pct" in c or "rate" in c or "ratio" in c or "占比" in c:
        return "%"
    if "gmv" in c or "amount" in c or "price" in c or "budget" in c or "cost" in c:
        return "元"
    if "cnt" in c or "count" in c or "orders" in c or "users" in c or "buyers" in c or "units" in c:
        return "个"
    return ""


def _fmt_num(v: Any) -> Any:
    if _is_num(v):
        return round(float(v), 2)
    return v


def build_visual(columns: list[str], rows: list[list], hint: str = "", question: str = ""
                 ) -> dict:
    n = len(rows)
    if n == 0 or not columns:
        return {"type": "empty", "option": None, "note": "查询结果为空"}

    kinds = [_col_kind(c, [r[i] for r in rows]) for i, c in enumerate(columns)]
    num_idx = [i for i, k in enumerate(kinds) if k == "num"]
    cat_idx = [i for i, k in enumerate(kinds) if k == "cat"]
    time_idx = [i for i, k in enumerate(kinds) if k == "time"]

    q = question or ""
    wants_share = any(w in q for w in ["占比", "比例", "构成", "分布", "结构", "百分比"])

    # ---------- 1. 单行 → KPI ----------
    if n == 1 and num_idx:
        kpis = [{"label": columns[i], "value": _fmt_num(rows[0][i])} for i in num_idx]
        for i in cat_idx[:2]:
            if rows[0][i] is not None:
                kpis.insert(0, {"label": columns[i], "value": rows[0][i]})
        return {"type": "kpi", "option": None, "kpis": kpis}

    # ---------- 2. 时间序列 ----------
    if time_idx and num_idx and n > 1:
        ti = time_idx[0]
        # 保证时间轴单调：模型偶尔漏写 ORDER BY，这里兜底排序
        order_key = sorted(range(n), key=lambda i: str(rows[i][ti]))
        rows = [rows[i] for i in order_key]
        yi = num_idx[0]
        x = [str(r[ti]) for r in rows]
        # 3 列：[时间, 分类, 数值] → 多序列
        if len(cat_idx) == 1 and len(columns) == 3:
            ci = cat_idx[0]
            groups: dict[str, list] = {}
            for r in rows:
                groups.setdefault(str(r[ci]), []).append((str(r[ti]), _fmt_num(r[yi])))
            order = sorted({str(r[ti]) for r in rows})
            series = []
            for name, pairs in sorted(groups.items(), key=lambda kv: -sum(
                    (p[1] or 0) for p in kv[1])):
                m = dict(pairs)
                series.append({"name": name, "type": "line", "smooth": True,
                               "data": [m.get(o) for o in order], "emphasis": {"focus": "series"}})
            return {"type": "line", "option": _axis_option(order, series, _unit_of(columns[yi]), True)}
        series = []
        for yi2 in num_idx[:3]:
            series.append({"name": columns[yi2], "type": "line", "smooth": True,
                           "data": [_fmt_num(r[yi2]) for r in rows],
                           "areaStyle": {"opacity": 0.08} if len(num_idx) == 1 else None})
        return {"type": "line", "option": _axis_option(x, series, _unit_of(columns[yi]), len(series) > 1)}

    # ---------- 3. 2 个数值 → 散点 ----------
    if len(num_idx) >= 2 and not cat_idx:
        return {"type": "scatter", "option": {
            "tooltip": {"trigger": "item"},
            "xAxis": {"name": columns[num_idx[0]], "type": "value",
                      "axisLine": {"lineStyle": {"color": "#64748B"}}},
            "yAxis": {"name": columns[num_idx[1]], "type": "value",
                      "splitLine": {"lineStyle": {"color": "#F1F1EC"}}},
            "series": [{"type": "scatter", "symbolSize": 9,
                        "itemStyle": {"color": PALETTE[0], "opacity": .75},
                        "data": [[_fmt_num(r[num_idx[0]]), _fmt_num(r[num_idx[1]])] for r in rows]}],
        }}

    # ---------- 4. 分类 + 数值 ----------
    if cat_idx and num_idx:
        ci, yi = cat_idx[0], num_idx[0]
        data = [(str(r[ci]), _fmt_num(r[yi])) for r in rows if r[yi] is not None]
        chart_hint = (hint or "").lower()
        if chart_hint in ("line", "area"):
            series = [{"name": columns[yi], "type": "line", "smooth": True,
                       "data": [v for _, v in data], "areaStyle": {"opacity": .1}}]
            return {"type": "line", "option": _axis_option([k for k, _ in data], series, "", False)}
        if (chart_hint == "pie" or (wants_share and len(data) <= 8)) and 1 < len(data) <= 30:
            return {"type": "pie", "option": {
                "tooltip": {"trigger": "item", "formatter": "{b}<br/>{c} ({d}%)"},
                "legend": {"bottom": 0, "textStyle": {"color": "#64748B"}, "type": "scroll"},
                "color": PALETTE,
                "series": [{"type": "pie", "radius": ["46%", "72%"], "center": ["50%", "46%"],
                            "avoidLabelOverlap": True, "itemStyle": {"borderRadius": 6,
                            "borderColor": "#FFFFFF", "borderWidth": 2.5},
                            "label": {"color": "#5A6270", "formatter": "{b}\n{d}%"},
                            "data": [{"name": k, "value": v} for k, v in data]}],
            }}
        if len(data) > 40:
            data = data[:40]
        # 横向柱状图更适合中文类目名
        horizontal = len(data) > 8 or max(len(k) for k, _ in data) > 6
        if horizontal:
            option = {
                "grid": {"left": 10, "right": 40, "top": 20, "bottom": 10, "containLabel": True},
                "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                "xAxis": {"type": "value", "splitLine": {"lineStyle": {"color": "#F1F1EC"}},
                          "name": _unit_of(columns[yi]), "nameLocation": "end", "nameGap": 12,
                          "nameTextStyle": {"color": "#A2A8B4", "fontSize": 10, "align": "right"},
                          "axisLabel": {"color": "#8B919C"}},
                "yAxis": {"type": "category", "data": [k for k, _ in data][::-1],
                          "axisLabel": {"color": "#5A6270"}},
                "series": [{"type": "bar", "name": columns[yi], "data": [v for _, v in data][::-1],
                            "barMaxWidth": 22, "itemStyle": {"borderRadius": [0, 6, 6, 0],
                            "color": _gradient("x")}}],
            }
            return {"type": "bar", "option": option}
        option = {
            "grid": {"left": 12, "right": 20, "top": 30, "bottom": 10, "containLabel": True},
            "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
            "xAxis": {"type": "category", "data": [k for k, _ in data],
                      "axisLabel": {"color": "#5A6270", "interval": 0, "hideOverlap": True,
                                    "rotate": 0 if len(data) <= 10 else 25, "margin": 10}},
            "yAxis": {"type": "value", "splitLine": {"lineStyle": {"color": "#F1F1EC"}},
                      "name": _unit_of(columns[yi]), "nameLocation": "end", "nameGap": 14,
                      "nameTextStyle": {"color": "#A2A8B4", "fontSize": 10, "align": "left"},
                      "axisLabel": {"color": "#8B919C"}},
            "series": [{"type": "bar", "name": columns[yi], "data": [v for _, v in data], "barMaxWidth": 34,
                        "itemStyle": {"borderRadius": [6, 6, 0, 0], "color": _gradient("y")}}],
        }
        return {"type": "bar", "option": option}

    # ---------- 5. 兜底：表格 ----------
    return {"type": "table", "option": None, "note": "结果维度较多，以明细表呈现"}


def _gradient(direction: str) -> dict:
    """同色系浅深渐变，避免蓝绿撞色带来的廉价感。"""
    return {"type": "linear", "x": 0, "y": 0, "x2": 1 if direction == "x" else 0,
            "y2": 0 if direction == "x" else 1,
            "colorStops": [{"offset": 0, "color": "#4C84EC"}, {"offset": 1, "color": "#1F5FE0"}]}


def _axis_option(x: list, series: list, yname: str, legend: bool) -> dict:
    unit = f"（{yname}）" if yname else ""
    return {
        "color": PALETTE,
        "grid": {"left": 12, "right": 24, "top": 40 if legend else 24, "bottom": 10,
                 "containLabel": True},
        "tooltip": {"trigger": "axis"},
        "legend": ({"top": 0, "textStyle": {"color": "#64748B"}, "type": "scroll",
                    "icon": "roundRect"} if legend else {"show": False}),
        "xAxis": {"type": "category", "data": x, "boundaryGap": len(x) < 20,
                  "axisLabel": {"color": "#8B919C", "hideOverlap": True},
                  "axisLine": {"lineStyle": {"color": "#E7E7E1"}}},
        "yAxis": {"type": "value", "name": unit, "nameLocation": "end", "nameGap": 16,
                  "nameTextStyle": {"color": "#A2A8B4", "align": "left", "fontSize": 11},
                  "splitLine": {"lineStyle": {"color": "#F1F1EC"}},
                  "axisLabel": {"color": "#8B919C"}},
        "series": [s for s in series if s],
    }

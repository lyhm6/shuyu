#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成报告用的两张示意图（PNG，2 倍分辨率，适合 A4 印刷）：

    docs/figures/fig_eval.png      评测结果：分题型准确率 + 45 题逐题结果 + 难度分布
    docs/figures/fig_dataflow.png  一次提问的数据流时序图

只依赖 Pillow，中文字体用 macOS 自带 PingFang / 思源。
"""
import json
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "docs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

S = 2  # 缩放倍数：所有坐标按 1x 设计，绘制时乘 2

INK = (11, 13, 16)
INK2 = (51, 56, 63)
MUTED = (107, 114, 128)
FAINT = (154, 160, 168)
LINE = (226, 226, 220)
LINE2 = (222, 222, 216)
BLUE = (26, 92, 224)
TEAL = (14, 140, 122)
AMBER = (214, 158, 46)
PAPER = (251, 249, 245)
SOFT = (242, 245, 253)
SOFT_T = (236, 247, 244)
SOFT_A = (253, 246, 233)


def font(size, bold=False):
    paths = [
        ("/System/Library/Fonts/PingFang.ttc", 1 if bold else 0),
        ("/System/Library/Fonts/Supplemental/Songti.ttc", 0),
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0),
    ]
    for p, idx in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size * S, index=idx)
            except Exception:
                try:
                    return ImageFont.truetype(p, size * S)
                except Exception:
                    continue
    return ImageFont.load_default()


def canvas(w, h, bg=(255, 255, 255)):
    im = Image.new("RGB", (w * S, h * S), bg)
    return im, ImageDraw.Draw(im)


def rr(d, box, r=8, fill=None, outline=None, width=1):
    x0, y0, x1, y1 = [v * S for v in box]
    d.rounded_rectangle((x0, y0, x1, y1), radius=r * S, fill=fill,
                        outline=outline, width=max(1, int(width * S)))


def text(d, xy, s, size=13, color=INK, anchor="la", bold=False):
    d.text((xy[0] * S, xy[1] * S), s, font=font(size, bold), fill=color, anchor=anchor)


def text_w(d, s, size, bold=False):
    b = d.textbbox((0, 0), s, font=font(size, bold))
    return (b[2] - b[0]) / S


def arrow(d, p0, p1, color=MUTED, width=1.2, dash=None):
    d.line([p0[0] * S, p0[1] * S, p1[0] * S, p1[1] * S], fill=color,
           width=max(1, int(width * S)))
    # 箭头
    import math
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    L, W = 7, 3.2
    tip = (p1[0] * S, p1[1] * S)
    left = (tip[0] - L * S * math.cos(ang) + W * S * math.sin(ang),
            tip[1] - L * S * math.sin(ang) - W * S * math.cos(ang))
    right = (tip[0] - L * S * math.cos(ang) - W * S * math.sin(ang),
             tip[1] - L * S * math.sin(ang) + W * S * math.cos(ang))
    d.polygon([tip, left, right], fill=color)


# ---------------------------------------------------------------- 图 1：评测
def fig_eval():
    data = json.loads((ROOT / "eval" / "eval_summary.json").read_text())
    by_type = data["by_type"]
    order = ["trend", "ranking", "comparison", "ratio",
             "distribution", "detail", "multi-table", "window"]
    names = {"trend": "趋势", "ranking": "排行", "comparison": "对比", "ratio": "比率",
             "distribution": "分布", "detail": "明细", "multi-table": "多表关联",
             "window": "窗口函数"}
    rows = [(names[k], by_type[k]) for k in order if k in by_type]

    W, H = 1200, 760
    im, d = canvas(W, H)
    text(d, (44, 34), "评测结果", 20, INK, bold=True)
    text(d, (44, 66), f"{data['evaluated']} 道中文问题 · 严格结果集比对 · "
                      f"平均 {data['avg_latency_ms']/1000:.2f}s", 11.5, MUTED)

    # 左：分题型条
    x0, y0 = 44, 118
    bar_x, bar_w = x0 + 74, 520
    for i, (label, v) in enumerate(rows):
        y = y0 + i * 34
        text(d, (x0, y + 5), label, 12, INK2)
        rr(d, (bar_x, y + 7, bar_x + bar_w, y + 19), r=6, fill=(242, 240, 234))
        pct = v["accuracy_pct"]
        w = bar_w * pct / 100
        col = TEAL if pct >= 99.9 else BLUE
        if w > 0:
            rr(d, (bar_x, y + 7, bar_x + w, y + 19), r=6, fill=col)
        text(d, (bar_x + bar_w + 12, y + 5), f"{pct:.0f}%" if pct == int(pct) else f"{pct:.1f}%",
             11.5, INK2)

    # 整体虚线与标注
    acc = data["accuracy_pct"]
    gx = bar_x + bar_w * acc / 100
    for yy in range(y0 + 2, y0 + len(rows) * 34 - 6, 8):
        d.line([gx * S, yy * S, gx * S, (yy + 4) * S], fill=AMBER, width=int(1.4 * S))
    text(d, (gx + 8, y0 - 24), f"整体 {acc:.2f}%", 12, AMBER, bold=True)

    # 右：45 题逐题结果格
    gx0, gy0 = 720, 150
    text(d, (gx0, 118), "逐题结果", 12, INK2, bold=True)
    text(d, (gx0 + 62, 119), "43 题一致 · 2 题偏差", 10.5, FAINT)
    solved = data["correct"]
    cols, gap, cell = 9, 7, 26
    for n in range(data["benchmark_total"]):
        r, c = divmod(n, cols)
        x = gx0 + c * (cell + gap)
        y = gy0 + r * (cell + gap)
        ok = n < solved
        rr(d, (x, y, x + cell, y + cell), r=5,
           fill=SOFT_T if ok else (253, 240, 238),
           outline=(198, 233, 225) if ok else (243, 214, 208))
        if ok:
            cx, cy = x + cell / 2, y + cell / 2
            d.line([(cx - 5) * S, cy * S, (cx - 1) * S, (cy + 4) * S], fill=TEAL,
                   width=int(1.6 * S))
            d.line([(cx - 1) * S, (cy + 4) * S, (cx + 6) * S, (cy - 5) * S], fill=TEAL,
                   width=int(1.6 * S))
        else:
            cx, cy = x + cell / 2, y + cell / 2
            d.line([(cx - 4) * S, (cy - 4) * S, (cx + 4) * S, (cy + 4) * S],
                   fill=(196, 96, 84), width=int(1.5 * S))
            d.line([(cx + 4) * S, (cy - 4) * S, (cx - 4) * S, (cy + 4) * S],
                   fill=(196, 96, 84), width=int(1.5 * S))

    # 难度分布
    dy = gy0 + 5 * (cell + gap) + 34
    text(d, (gx0, dy), "难度分布", 12, INK2, bold=True)
    diff_names = {"easy": "简单", "medium": "中等", "hard": "困难"}
    for i, (k, label) in enumerate(diff_names.items()):
        v = data["by_difficulty"].get(k)
        if not v:
            continue
        y = dy + 28 + i * 30
        text(d, (gx0, y + 4), label, 11.5, MUTED)
        bx = gx0 + 48
        rr(d, (bx, y + 6, bx + 250, y + 17), r=6, fill=(242, 240, 234))
        w = 250 * v["accuracy_pct"] / 100
        if w > 0:
            rr(d, (bx, y + 6, bx + w, y + 17), r=6,
               fill=TEAL if v["accuracy_pct"] >= 99.9 else AMBER)
        text(d, (bx + 262, y + 3), f"{v['correct']}/{v['total']}", 11, INK2)

    # 脚注
    text(d, (44, H - 34), "数据来源：eval/run_eval.py 全量 45 题；判定标准为结果集逐行一致。",
         10, FAINT)
    im.save(FIG / "fig_eval.png", quality=95)
    print("saved", FIG / "fig_eval.png")


# ---------------------------------------------------------------- 图 2：数据流
def fig_dataflow():
    W, H = 1200, 700
    im, d = canvas(W, H)
    text(d, (44, 30), "一次提问的数据流", 19, INK, bold=True)
    text(d, (44, 60), "从浏览器发出问题到图表出现在界面上，服务端共经历 7 个阶段，全程通过 SSE 流式回传。",
         11, MUTED)

    lanes = [
        ("浏览器", "提问 · 渲染", 0, 66, 200),
        ("FastAPI", "路由 · 流式响应", 1, 300, 200),
        ("语义层", "BM25 召回", 2, 540, 170),
        ("大模型", "生成 SQL / 洞察", 3, 780, 170),
        ("DuckDB", "只读执行", 4, 1010, 150),
    ]
    lane_y = 140
    lane_h = 470
    for name, sub, i, x, w in lanes:
        rr(d, (x, lane_y, x + w, lane_y + lane_h), r=10, fill=None, outline=LINE)
        text(d, (x + 14, lane_y + 12), name, 12.5, INK, bold=True)
        text(d, (x + 14, lane_y + 32), sub, 10, FAINT)

    steps = [
        ("提问文本", "浏览器", "FastAPI", 0, 0.06, 1),
        ("解析 → 意图识别", "FastAPI", "FastAPI", 1, 0.10, 0),
        ("BM25 检索上下文", "FastAPI", "语义层", 1, 0.24, 1),
        ("命中表 / 口径 / 示例", "语义层", "FastAPI", 2, 0.38, -1),
        ("Prompt + 上下文", "FastAPI", "大模型", 1, 0.50, 1),
        ("SQL（JSON）", "大模型", "FastAPI", 3, 0.60, -1),
        ("安全网关校验", "FastAPI", "FastAPI", 1, 0.68, 0),
        ("SELECT 执行", "FastAPI", "DuckDB", 1, 0.76, 1),
        ("结果集", "DuckDB", "FastAPI", 4, 0.84, -1),
        ("SSE 事件流", "FastAPI", "浏览器", 1, 0.94, -1),
    ]
    lane_x = {i: (x, x + w) for i, (_, _, _, x, w) in enumerate([(n, s, i, x, w) for n, s, i, x, w in lanes])}

    def lane_y_at(idx, k):
        return lane_y + 70 + idx * 34 + (k % 3) * 6

    for label, a, b, ai, _, direction in steps:
        ay = lane_y_at(ai, int(_ * 10))
        bi = next(i for i, (n, _, _, _, _) in enumerate(lanes) if n == b)
        by = ay
        xa = lane_x[ai][0] + 30
        xb = lane_x[bi][0] + 30 if direction != 0 else lane_x[ai][0] + 30
        if a == b or direction == 0:  # 同一泳道：自循环
            xa = lane_x[ai][0] + 30
            xb = lane_x[ai][1] - 30
            arrow(d, (xa, ay), (xb, ay), color=MUTED, width=1.1)
            text(d, ((xa + xb) / 2, ay - 16), label, 9.5, MUTED, anchor="ma")
        elif direction > 0:
            arrow(d, (lane_x[ai][1] - 24, ay), (lane_x[bi][0] + 24, by), color=BLUE, width=1.2)
            text(d, ((lane_x[ai][1] + lane_x[bi][0]) / 2, ay - 15), label, 9.5, INK2, anchor="ma")
        else:
            arrow(d, (lane_x[ai][0] + 24, ay), (lane_x[bi][1] - 24, by), color=TEAL, width=1.2)
            text(d, ((lane_x[ai][0] + lane_x[bi][1]) / 2, ay - 15), label, 9.5, INK2, anchor="ma")

    # 底部时间轴
    ty = lane_y + lane_h + 34
    d.line([(80) * S, ty * S, (W - 80) * S, ty * S], fill=LINE2, width=int(1 * S))
    for i, (label, t) in enumerate([("0ms", 0.0), ("~600ms", 0.33), ("~1.2s", 0.66), ("~2.2s", 1.0)]):
        x = 80 + (W - 160) * t
        d.ellipse([(x - 3) * S, (ty - 3) * S, (x + 3) * S, (ty + 3) * S], fill=MUTED)
        text(d, (x, ty + 10), label, 9.5, FAINT, anchor="ma")
    text(d, (80, ty - 20), "时间", 9.5, FAINT)

    text(d, (44, H - 30), "注：图中耗时为本机平均端到端 2.25s 的近似分段，非严格计时。",
         10, FAINT)
    im.save(FIG / "fig_dataflow.png", quality=95)
    print("saved", FIG / "fig_dataflow.png")


if __name__ == "__main__":
    fig_eval()
    fig_dataflow()

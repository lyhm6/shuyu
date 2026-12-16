#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成报告用的数据图表（白底、印刷级），数据全部来自 shuyu.duckdb 实际查询。"""
import json
import os
from pathlib import Path

import duckdb
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "docs" / "figures"
ECHARTS = (ROOT / "web" / "echarts.min.js").as_uri()
EXE = os.path.expanduser("~/.cache/pw/chrome-mac/Chromium.app/Contents/MacOS/Chromium")

con = duckdb.connect(str(ROOT / "shuyu.duckdb"), read_only=True)

TREND = con.execute("""
    SELECT strftime(order_date,'%Y-%m') ym, ROUND(SUM(amount)/10000, 1) gmv
    FROM orders WHERE status='已完成' GROUP BY 1 ORDER BY 1
""").fetchall()

CATS = con.execute("""
    SELECT category_l1, ROUND(SUM(amount)/10000, 1) gmv
    FROM v_sales WHERE status='已完成' GROUP BY 1 ORDER BY 2 ASC
""").fetchall()

REFUND = con.execute("""
    SELECT reason, COUNT(*) cnt FROM refunds GROUP BY 1 ORDER BY 2 DESC
""").fetchall()

CHANNEL = con.execute("""
    SELECT channel,
           ROUND(100.0*SUM(order_cnt)/SUM(uv), 3) cvr,
           ROUND(SUM(gmv)/10000, 1) gmv
    FROM traffic_daily GROUP BY 1 ORDER BY gmv DESC
""").fetchall()

TEMPLATE = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<style>
 *{{box-sizing:border-box;margin:0;padding:0}}
 body{{width:{w}px;height:{h}px;background:#fff;font-family:"PingFang SC","Hiragino Sans GB",sans-serif}}
 #c{{width:100%;height:100%}}
</style></head><body><div id="c"></div>
<script src="{echarts}"></script>
<script>
const opt = {option};
echarts.init(document.getElementById('c')).setOption(opt);
</script></body></html>"""

BASE = {
    "color": ["#2E6BE6", "#0EA5A0", "#F59E0B", "#EF4444", "#8B5CF6", "#3B82F6", "#EC4899"],
    "textStyle": {"fontFamily": "PingFang SC, Hiragino Sans GB, sans-serif", "color": "#334155"},
    "grid": {"left": 62, "right": 26, "top": 42, "bottom": 40},
    "tooltip": {"trigger": "axis"},
}

charts = {}

opt = {
    **BASE,
    "xAxis": {"type": "category", "data": [r[0] for r in TREND],
              "axisLabel": {"color": "#475569", "fontSize": 12},
              "axisLine": {"lineStyle": {"color": "#CBD5E1"}},
              "axisTick": {"show": False}},
    "yAxis": {"type": "value", "name": "成交额（万元）", "nameTextStyle": {"color": "#64748B", "fontSize": 11.5},
              "axisLabel": {"color": "#64748B", "fontSize": 11.5},
              "splitLine": {"lineStyle": {"color": "#EDF1F7"}}},
    "series": [{"type": "line", "data": [r[1] for r in TREND], "smooth": True, "symbol": "circle",
                "symbolSize": 5, "lineStyle": {"width": 2.6},
                "itemStyle": {"color": "#2E6BE6"},
                "areaStyle": {"color": {"type": "linear", "x": 0, "y": 0, "x2": 0, "y2": 1,
                                        "colorStops": [{"offset": 0, "color": "rgba(46,107,230,.26)"},
                                                       {"offset": 1, "color": "rgba(46,107,230,.01)"}]}},
                "markPoint": {"symbolSize": 42, "label": {"fontSize": 10, "color": "#fff"},
                              "data": [{"type": "max", "name": "峰值"}, {"type": "min", "name": "谷值"}]}}],
}
charts["fig_trend"] = (opt, 940, 420)

opt = {
    **BASE,
    "grid": {"left": 96, "right": 60, "top": 24, "bottom": 34},
    "xAxis": {"type": "value", "axisLabel": {"color": "#64748B", "fontSize": 11.5},
              "splitLine": {"lineStyle": {"color": "#EDF1F7"}}},
    "yAxis": {"type": "category", "data": [r[0] for r in CATS],
              "axisLabel": {"color": "#334155", "fontSize": 12.5},
              "axisLine": {"show": False}, "axisTick": {"show": False}},
    "series": [{"type": "bar", "data": [r[1] for r in CATS], "barWidth": 20,
                "itemStyle": {"borderRadius": [0, 5, 5, 0],
                              "color": {"type": "linear", "x": 0, "y": 0, "x2": 1, "y2": 0,
                                        "colorStops": [{"offset": 0, "color": "#5B8DEF"},
                                                       {"offset": 1, "color": "#2E6BE6"}]}},
                "label": {"show": True, "position": "right", "color": "#334155", "fontSize": 11.5,
                          "formatter": "{c} 万"}}],
}
charts["fig_category"] = (opt, 940, 400)

opt = {
    **BASE,
    "grid": {"left": 62, "right": 58, "top": 48, "bottom": 40},
    "legend": {"top": 8, "textStyle": {"color": "#475569", "fontSize": 11.5}},
    "xAxis": {"type": "category", "data": [r[0] for r in CHANNEL],
              "axisLabel": {"color": "#475569", "fontSize": 12},
              "axisLine": {"lineStyle": {"color": "#CBD5E1"}}, "axisTick": {"show": False}},
    "yAxis": [
        {"type": "value", "name": "转化率（%）", "nameTextStyle": {"color": "#64748B", "fontSize": 11.5},
         "axisLabel": {"color": "#64748B", "fontSize": 11.5},
         "splitLine": {"lineStyle": {"color": "#EDF1F7"}}},
        {"type": "value", "name": "成交额（万元）", "nameTextStyle": {"color": "#64748B", "fontSize": 11.5},
         "axisLabel": {"color": "#64748B", "fontSize": 11.5}, "splitLine": {"show": False}},
    ],
    "series": [
        {"name": "转化率", "type": "line", "data": [r[1] for r in CHANNEL], "symbol": "circle",
         "symbolSize": 7, "lineStyle": {"width": 2.4}, "itemStyle": {"color": "#2E6BE6"},
         "itemStyle": {"borderRadius": [5, 5, 0, 0], "color": "#2E6BE6"},
         "label": {"show": True, "position": "top", "fontSize": 11, "color": "#2E6BE6", "formatter": "{c}%"}},
        {"name": "成交额", "type": "bar", "yAxisIndex": 1, "data": [r[2] for r in CHANNEL],
         "barWidth": 30, "itemStyle": {"borderRadius": [5, 5, 0, 0], "color": "#0EA5A0"}},
    ],
}
charts["fig_channel"] = (opt, 940, 420)

opt = {
    **BASE,
    "tooltip": {"trigger": "item", "formatter": "{b}<br/>{c} 单（{d}%）"},
    "legend": {"orient": "vertical", "right": 30, "top": "middle",
               "textStyle": {"color": "#475569", "fontSize": 12}, "itemWidth": 12, "itemHeight": 12},
    "series": [{"type": "pie", "radius": ["42%", "68%"], "center": ["38%", "52%"],
                "avoidLabelOverlap": True,
                "itemStyle": {"borderColor": "#fff", "borderWidth": 2},
                "label": {"color": "#334155", "fontSize": 11.5, "formatter": "{d}%"},
                "data": [{"name": r[0], "value": r[1]} for r in REFUND]}],
}
charts["fig_refund"] = (opt, 940, 400)

print("数据准备完毕：", [k for k in charts])
for name, (opt, w, h) in charts.items():
    html = Path(f"/tmp/{name}.html")
    html.write_text(TEMPLATE.format(w=w, h=h, echarts=ECHARTS,
                                    option=json.dumps(opt, ensure_ascii=False)))
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=EXE, headless=True, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2.6)
        pg.goto(html.as_uri(), wait_until="networkidle")
        pg.wait_for_timeout(900)
        pg.screenshot(path=str(FIG / f"{name}.png"))
        b.close()
    print("  ->", name, (FIG / f"{name}.png").stat().st_size // 1024, "KB")

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""根据 eval/eval_summary.json 生成分题型准确率图（白底印刷级）。"""
import json
from pathlib import Path
import os
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "docs" / "figures"
ECHARTS = (ROOT / "web" / "echarts.min.js").as_uri()
EXE = os.path.expanduser("~/.cache/pw/chrome-mac/Chromium.app/Contents/MacOS/Chromium")

ev = json.loads((ROOT / "eval" / "eval_summary.json").read_text(encoding="utf-8"))
NAME = {"trend": "趋势", "ranking": "排行", "comparison": "对比", "ratio": "比率",
        "distribution": "分布", "detail": "明细", "multi-table": "多表关联", "window": "窗口函数"}
rows = [(NAME.get(k, k), v["accuracy_pct"], v["total"]) for k, v in ev["by_type"].items()]
rows.sort(key=lambda x: x[1])

opt = {
    "textStyle": {"fontFamily": "PingFang SC, Hiragino Sans GB, sans-serif", "color": "#334155"},
    "grid": {"left": 96, "right": 70, "top": 22, "bottom": 34},
    "xAxis": {"type": "value", "min": 0, "max": 100,
              "axisLabel": {"color": "#64748B", "fontSize": 11.5, "formatter": "{value}%"},
              "splitLine": {"lineStyle": {"color": "#EDF1F7"}}},
    "yAxis": {"type": "category", "data": [r[0] for r in rows],
              "axisLabel": {"color": "#334155", "fontSize": 12.5},
              "axisLine": {"show": False}, "axisTick": {"show": False}},
    "series": [{
        "type": "bar", "data": [r[1] for r in rows], "barWidth": 20,
        "itemStyle": {"borderRadius": [0, 5, 5, 0],
                      "color": {"type": "linear", "x": 0, "y": 0, "x2": 1, "y2": 0,
                                "colorStops": [{"offset": 0, "color": "#22D3A6"},
                                               {"offset": 1, "color": "#0EA5A0"}]}},
        "label": {"show": True, "position": "right", "color": "#0F766E", "fontSize": 11.5,
                  "formatter": "{c}%"},
        "markLine": {"silent": True, "symbol": "none",
                     "lineStyle": {"color": "#F59E0B", "type": "dashed", "width": 1.4},
                     "label": {"formatter": f"整体 {ev['accuracy_pct']}%", "color": "#B45309",
                               "fontSize": 11, "position": "end"},
                     "data": [{"xAxis": ev["accuracy_pct"]}]},
    }],
}
W, H = 940, 400
html = Path("/tmp/fig_eval.html")
html.write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>*{{margin:0;padding:0}}body{{width:{W}px;height:{H}px;background:#fff}}
#c{{width:100%;height:100%}}</style></head><body><div id="c"></div>
<script src="{ECHARTS}"></script><script>echarts.init(document.getElementById('c')).setOption({json.dumps(opt, ensure_ascii=False)});</script>
</body></html>""", encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE, headless=True, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2.6)
    pg.goto(html.as_uri(), wait_until="networkidle"); pg.wait_for_timeout(900)
    pg.screenshot(path=str(FIG / "fig_eval.png")); b.close()
print("saved fig_eval.png")

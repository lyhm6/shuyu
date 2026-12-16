#!/usr/bin/env python3
"""把 docs/diagrams 下的 HTML 设计稿渲染为 300dpi 级别 PNG（供 Word 报告插入）。"""
import os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
DIAG = HERE / "diagrams"
FIG = HERE / "figures"
EXE = os.path.expanduser("~/.cache/pw/chrome-mac/Chromium.app/Contents/MacOS/Chromium")

def render(html: Path, out: Path, dsf: float = 2.0):
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=EXE, headless=True, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1120, "height": 800}, device_scale_factor=dsf)
        pg.goto(html.as_uri(), wait_until="networkidle")
        el = pg.query_selector("body")
        el.screenshot(path=str(out), omit_background=False)
        b.close()
    print("rendered", out.name, out.stat().st_size // 1024, "KB")

if __name__ == "__main__":
    FIG.mkdir(exist_ok=True)
    files = sys.argv[1:] or [p.name for p in DIAG.glob("fig_*.html")]
    for f in files:
        h = DIAG / Path(f).name
        render(h, FIG / (h.stem + ".png"))

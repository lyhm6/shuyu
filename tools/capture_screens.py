#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为结课报告拍摄界面截图（1440×880 @2x，白底主题）。"""
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures"
EXE = os.path.expanduser("~/.cache/pw/chrome-mac/Chromium.app/Contents/MacOS/Chromium")
URL = "http://127.0.0.1:8848"


def main() -> None:
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=EXE, headless=True, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1440, "height": 880}, device_scale_factor=2)
        pg.goto(URL, wait_until="networkidle")
        pg.wait_for_timeout(3600)
        pg.screenshot(path=str(OUT / "ui_home.png"))

        pg.fill("#input", "各渠道的转化率谁最高？")
        pg.click("#btn-send")
        pg.wait_for_function(
            "() => !document.querySelector('#running').classList.contains('show')", timeout=120000)
        pg.wait_for_timeout(1800)
        pg.screenshot(path=str(OUT / "ui_query.png"))

        pg.click(".tab[data-pane='pane-sql']")
        pg.wait_for_timeout(600)
        pg.screenshot(path=str(OUT / "ui_sql.png"))

        pg.click(".tab[data-pane='pane-trace']")
        pg.wait_for_timeout(700)
        pg.screenshot(path=str(OUT / "ui_trace.png"))

        pg.click(".tab[data-pane='pane-table']")
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(OUT / "ui_table.png"))

        pg.click(".tab[data-pane='pane-chart']")
        pg.fill("#input", "再看一下按月的变化")
        pg.click("#btn-send")
        pg.wait_for_function(
            "() => !document.querySelector('#running').classList.contains('show')", timeout=120000)
        pg.wait_for_timeout(1800)
        pg.screenshot(path=str(OUT / "ui_multiturn.png"))
        b.close()
    print("screenshots saved to", OUT)


if __name__ == "__main__":
    main()

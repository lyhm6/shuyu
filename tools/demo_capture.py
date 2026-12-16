#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
录制「数语」产品演示片段
========================
用 Playwright 驱动真实页面，通过 CDP Page.startScreencast 抓取每一帧画面，
同时记录每个演示动作的时间戳（marks），供后续配音与字幕对齐。

产物：
    video/frames/f00000.jpg ...
    video/marks.json    {name, t, ...}
"""
from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "video"
FRAMES = OUT / "frames"
EXE = os.path.expanduser("~/.cache/pw/chrome-mac/Chromium.app/Contents/MacOS/Chromium")
VIEW_W, VIEW_H = 1600, 900

CURSOR_JS = r"""
(() => {
  const style = document.createElement('style');
  style.textContent = `
    #__cursor { position: fixed; left: 0; top: 0; width: 22px; height: 22px; z-index: 99999;
      pointer-events: none; transition: transform .45s cubic-bezier(.22,.61,.36,1);
      transform: translate(-40px,-40px); filter: drop-shadow(0 2px 4px rgba(0,0,0,.5)); }
    #__cursor svg { width: 22px; height: 22px; }
    #__ripple { position: fixed; left: 0; top: 0; width: 10px; height: 10px; border-radius: 50%;
      border: 2px solid rgba(76,141,255,.9); z-index: 99998; pointer-events: none; opacity: 0;
      transform: translate(-50%,-50%); }
    #__ripple.go { animation: __rip .55s ease-out; }
    @keyframes __rip { 0% { width:10px;height:10px;opacity:.9 } 100% { width:64px;height:64px;opacity:0 } }
  `;
  document.head.appendChild(style);
  const c = document.createElement('div');
  c.id = '__cursor';
  c.innerHTML = '<svg viewBox="0 0 24 24" fill="#fff" stroke="#0b1220" stroke-width="1.4"><path d="M5 3l14 8-6 1.6L9.6 19z"/></svg>';
  document.body.appendChild(c);
  const r = document.createElement('div');
  r.id = '__ripple';
  document.body.appendChild(r);
  window.__cursorTo = (x, y) => { c.style.transform = `translate(${x-3}px, ${y-3}px)`; };
  window.__rippleAt = (x, y) => {
    r.style.left = x + 'px'; r.style.top = y + 'px';
    r.classList.remove('go'); void r.offsetWidth; r.classList.add('go');
  };
})();
"""


def scene_marks():
    marks: list[dict] = []
    t0 = time.time()

    def mark(name: str) -> None:
        marks.append({"name": name, "t": round(time.time() - t0, 3)})
        print(f"  mark {name:<10} @ {marks[-1]['t']:.2f}s")

    def move_to(page, selector: str, dy: int = 0):
        box = page.locator(selector).first.bounding_box()
        if not box:
            return
        x = box["x"] + box["width"] / 2
        y = box["y"] + box["height"] / 2 + dy
        page.evaluate("([x,y]) => window.__cursorTo(x,y)", [x, y])
        page.wait_for_timeout(420)
        return x, y

    def click_soft(page, selector: str):
        pos = move_to(page, selector)
        if pos:
            page.evaluate("([x,y]) => window.__rippleAt(x,y)", list(pos))
        page.wait_for_timeout(140)
        page.locator(selector).first.click()

    def wait_done(page, extra=1800):
        page.wait_for_function(
            "() => { const r = document.querySelector('#running'); return r && !r.classList.contains('show'); }",
            timeout=120000)
        page.wait_for_timeout(extra)

    FRAMES.mkdir(parents=True, exist_ok=True)
    for f in FRAMES.glob("*.jpg"):
        f.unlink()

    frames: list[tuple[float, str]] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=EXE, headless=True,
                                    args=["--no-sandbox", "--force-device-scale-factor=1"])
        page = browser.new_page(viewport={"width": VIEW_W, "height": VIEW_H},
                                device_scale_factor=1)
        page.goto("http://127.0.0.1:8848", wait_until="networkidle")
        page.add_script_tag(content=CURSOR_JS)
        page.wait_for_timeout(1500)

        cdp = page.context.new_cdp_session(page)

        def on_frame(params):
            data = base64.b64decode(params["data"])
            fn = FRAMES / f"f{len(frames):05d}.jpg"
            fn.write_bytes(data)
            frames.append((round(time.time() - t0, 3), str(fn)))
            try:
                cdp.send("Page.screencastFrameAck", {"sessionId": params["sessionId"]})
            except Exception:
                pass

        cdp.on("Page.screencastFrame", on_frame)
        cdp.send("Page.startScreencast", {
            "format": "jpeg", "quality": 90,
            "maxWidth": VIEW_W, "maxHeight": VIEW_H, "everyNthFrame": 1})

        # ---------------- 场景 1：首页浏览 ----------------
        mark("home")
        page.wait_for_timeout(600)
        for sel in [".kpi:nth-child(1)", ".kpi:nth-child(2)", ".kpi:nth-child(4)"]:
            move_to(page, sel)
            page.wait_for_timeout(700)
        page.wait_for_timeout(600)

        # ---------------- 场景 2：第一个问题 ----------------
        mark("q1")
        move_to(page, "#input")
        page.wait_for_timeout(300)
        page.click("#input")
        page.type("#input", "2024年每个月的成交额趋势", delay=55)
        page.wait_for_timeout(500)
        click_soft(page, "#btn-send")
        wait_done(page, extra=4200)

        # ---------------- 场景 3：品类排行 ----------------
        mark("q2")
        page.wait_for_timeout(300)
        move_to(page, "#input")
        page.click("#input")
        page.type("#input", "成交额最高的前五个品类", delay=55)
        page.wait_for_timeout(400)
        click_soft(page, "#btn-send")
        wait_done(page, extra=3800)

        # ---------------- 场景 4：大促对比 ----------------
        mark("q3")
        page.wait_for_timeout(300)
        move_to(page, "#input")
        page.click("#input")
        page.type("#input", "618和双11哪个卖得好", delay=55)
        page.wait_for_timeout(400)
        click_soft(page, "#btn-send")
        wait_done(page, extra=3800)

        # ---------------- 场景 5：多轮追问 ----------------
        mark("q4")
        page.wait_for_timeout(300)
        move_to(page, "#input")
        page.click("#input")
        page.type("#input", "再看一下按渠道拆开", delay=55)
        page.wait_for_timeout(400)
        click_soft(page, "#btn-send")
        wait_done(page, extra=4000)

        # ---------------- 场景 6：SQL 与执行轨迹 ----------------
        mark("sql")
        move_to(page, ".tab[data-pane='pane-sql']")
        click_soft(page, ".tab[data-pane='pane-sql']")
        page.wait_for_timeout(3200)
        mark("trace")
        click_soft(page, ".tab[data-pane='pane-trace']")
        page.wait_for_timeout(4200)
        click_soft(page, ".tab[data-pane='pane-chart']")
        page.wait_for_timeout(1500)

        # ---------------- 场景 7：导出能力 ----------------
        mark("export")
        move_to(page, "#btn-csv")
        page.wait_for_timeout(500)
        click_soft(page, "#btn-png")
        page.wait_for_timeout(1600)

        mark("end")
        cdp.send("Page.stopScreencast")
        page.wait_for_timeout(300)
        browser.close()

    (OUT / "marks.json").write_text(json.dumps(
        {"marks": marks, "frames": frames, "duration": round(time.time() - t0, 3),
         "viewport": [VIEW_W, VIEW_H]}, ensure_ascii=False), encoding="utf-8")
    print(f"\n帧数 {len(frames)}，总时长 {marks[-1]['t']:.1f}s，帧目录 {FRAMES}")


if __name__ == "__main__":
    scene_marks()

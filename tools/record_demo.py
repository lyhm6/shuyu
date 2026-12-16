#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动录制一段演示视频：炫技页 → 进入智能体 → 提问 → 结果。

产出：
    video/数语演示-原始.webm   Playwright 录制的原始文件
    video/数语演示.mp4        转码后的成片（H.264 / 1080p）

用法：
    .venv/bin/python tools/record_demo.py
"""
import os
import shutil
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "video"
OUT.mkdir(exist_ok=True)
BASE = "http://127.0.0.1:8848"
EXE = os.path.expanduser("~/.cache/pw/chrome-mac/Chromium.app/Contents/MacOS/Chromium")

VW, VH = 1920, 1080


def smooth_scroll(page, y, ms=900):
    """平滑滚动到目标位置，让画面里能看到过程。"""
    page.evaluate(
        """([y, ms]) => new Promise((res) => {
            const start = window.scrollY;
            const delta = y - start;
            const t0 = performance.now();
            function step(now) {
                const k = Math.min(1, (now - t0) / ms);
                const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
                window.scrollTo(0, start + delta * e);
                if (k < 1) requestAnimationFrame(step);
                else res();
            }
            requestAnimationFrame(step);
        })""",
        [y, ms],
    )
    page.wait_for_timeout(120)


def scroll_to_sel(page, sel, offset=0, ms=900):
    y = page.evaluate(
        """([sel, offset]) => {
            const el = document.querySelector(sel);
            if (!el) return window.scrollY;
            return el.getBoundingClientRect().top + window.scrollY + offset;
        }""",
        [sel, offset],
    )
    smooth_scroll(page, y, ms)


def preflight(p):
    """先确认大模型链路通，再开始录制，避免录到一半报错。"""
    b = p.chromium.launch(executable_path=EXE, headless=True, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1280, "height": 800})
    pg.goto(f"{BASE}/", wait_until="networkidle")
    pg.wait_for_timeout(3200)
    pg.fill("#input", "各渠道的转化率谁最高？")
    pg.click("#btn-send")
    try:
        pg.wait_for_function("() => !document.querySelector('#running').classList.contains('show')", timeout=60000)
    except Exception:
        b.close()
        return False
    txt = pg.locator(".msg.agent").last.inner_text()
    b.close()
    return "LLMError" not in txt and "失败" not in txt


def main():
    with sync_playwright() as p:
        if not preflight(p):
            raise SystemExit("模型链路不通，稍后再录")
        browser = p.chromium.launch(
            executable_path=EXE, headless=True,
            args=["--no-sandbox", "--hide-scrollbars", "--force-device-scale-factor=1"],
        )
        ctx = browser.new_context(
            viewport={"width": VW, "height": VH},
            device_scale_factor=1,
            record_video_dir=str(OUT),
            record_video_size={"width": VW, "height": VH},
            locale="zh-CN",
        )
        page = ctx.new_page()
        logs = []
        page.on("pageerror", lambda e: logs.append(str(e)))

        # ---------------------------------------------------------- 炫技页（节奏快版）
        page.goto(f"{BASE}/showcase", wait_until="networkidle")
        page.wait_for_timeout(2000)
        page.mouse.move(1000, 380)
        page.wait_for_timeout(400)
        page.mouse.move(1250, 460, steps=14)
        page.wait_for_timeout(700)
        page.mouse.move(1380, 400, steps=12)
        page.wait_for_timeout(800)

        scroll_to_sel(page, "#scale", -60, 750)
        page.wait_for_timeout(2200)                      # 数字翻滚

        scroll_to_sel(page, "#how", -20, 750)
        page.wait_for_timeout(1400)
        page.evaluate("window.scrollBy(0, 560)")
        page.wait_for_timeout(1500)
        page.evaluate("window.scrollBy(0, 560)")
        page.wait_for_timeout(1500)
        page.evaluate("window.scrollBy(0, 560)")
        page.wait_for_timeout(1500)
        page.evaluate("window.scrollBy(0, 500)")
        page.wait_for_timeout(1400)

        scroll_to_sel(page, "#manifesto", 0, 800)
        page.wait_for_timeout(1900)
        page.mouse.move(980, 520, steps=12)
        page.wait_for_timeout(900)

        scroll_to_sel(page, "#car", -20, 750)
        page.wait_for_timeout(700)
        page.mouse.move(760, 660, steps=12)
        page.wait_for_timeout(700)
        page.mouse.move(1180, 660, steps=14)
        page.wait_for_timeout(1600)

        scroll_to_sel(page, "#shot", 0, 750)
        page.wait_for_timeout(700)
        page.evaluate("window.scrollBy(0, 460)")
        page.wait_for_timeout(1200)
        page.evaluate("window.scrollBy(0, 460)")
        page.wait_for_timeout(1300)

        scroll_to_sel(page, "#compare", -60, 750)
        page.wait_for_timeout(700)
        box = page.locator("#cmp").bounding_box()
        if box:
            cx, cy = box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5
            page.mouse.move(cx, cy)
            page.mouse.down()
            page.mouse.move(box["x"] + box["width"] * 0.22, cy, steps=18)
            page.mouse.up()
            page.wait_for_timeout(600)
            page.mouse.move(cx, cy)
            page.mouse.down()
            page.mouse.move(box["x"] + box["width"] * 0.64, cy, steps=18)
            page.mouse.up()
            page.wait_for_timeout(1100)

        scroll_to_sel(page, "#proof", -50, 750)
        page.wait_for_timeout(2000)                      # 评测图表

        scroll_to_sel(page, "#scale", -40, 750)
        page.wait_for_timeout(500)
        page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
        page.wait_for_timeout(1200)
        page.mouse.move(1700, 60, steps=14)
        page.wait_for_timeout(600)

        # ---------------------------------------------------------- 进入智能体
        page.click(".nav .cta")
        page.wait_for_url(f"{BASE}/", timeout=15000)
        page.wait_for_timeout(6200)                      # 粒子加载 + 逐字标题

        # ---------------------------------------------------------- 提问
        page.fill("#input", "")
        page.locator("#input").press_sequentially("各渠道的转化率谁最高？", delay=85)
        page.wait_for_timeout(900)
        page.click("#btn-send")
        page.wait_for_timeout(1600)                      # 阶段轨
        try:
            page.wait_for_function(
                "() => !document.querySelector('#running').classList.contains('show')",
                timeout=180000,
            )
        except Exception:
            page.screenshot(path=str(OUT / "失败瞬间.png"))
            print("等待结果超时：", page.locator("#running-text").inner_text())
            raise
        page.wait_for_timeout(3400)                      # 图表 + 洞察
        # 悬停图表看 tooltip
        cb = page.locator("#chart-wrap").bounding_box()
        if cb:
            page.mouse.move(cb["x"] + cb["width"] * 0.55, cb["y"] + cb["height"] * 0.45, steps=14)
            page.wait_for_timeout(1800)
            page.mouse.move(cb["x"] + cb["width"] * 0.72, cb["y"] + cb["height"] * 0.42, steps=14)
            page.wait_for_timeout(1600)
        page.click(".tab[data-pane='pane-sql']")
        page.wait_for_timeout(3200)                      # SQL 打字机
        page.click(".tab[data-pane='pane-trace']")
        page.wait_for_timeout(2600)                      # 执行轨迹
        page.click(".tab[data-pane='pane-chart']")
        page.wait_for_timeout(1400)

        # 档位滑杆
        page.click("#effort-trigger")
        page.wait_for_timeout(900)
        sb = page.locator("#ep-slider").bounding_box()
        if sb:
            page.mouse.move(sb["x"] + sb["width"] * 0.34, sb["y"] + sb["height"] / 2)
            page.mouse.down()
            page.mouse.move(sb["x"] + sb["width"] * 0.98, sb["y"] + sb["height"] / 2, steps=22)
            page.wait_for_timeout(900)
            page.mouse.up()
            page.wait_for_timeout(1800)
        page.keyboard.press("Escape")
        page.wait_for_timeout(900)

        # 追问问一句（多轮改写）
        page.fill("#input", "")
        page.locator("#input").press_sequentially("那抖音直播和微信小程序差多少？", delay=80)
        page.wait_for_timeout(800)
        page.click("#btn-send")
        page.wait_for_timeout(1500)
        page.wait_for_function(
            "() => !document.querySelector('#running').classList.contains('show')",
            timeout=180000,
        )
        page.wait_for_timeout(3600)

        # 历史提问
        page.click("#btn-history")
        page.wait_for_timeout(2600)
        page.keyboard.press("Escape")
        page.wait_for_timeout(900)

        # 收藏
        page.hover(".msg.user")
        page.wait_for_timeout(1400)
        page.click(".star-btn")
        page.wait_for_timeout(1500)

        # 快捷键面板
        page.keyboard.press("?")
        page.wait_for_timeout(3000)
        page.keyboard.press("Escape")
        page.wait_for_timeout(900)

        # 命令面板
        page.keyboard.press("Meta+k")
        page.wait_for_timeout(900)
        page.locator("#cmdk-input").press_sequentially("深度", delay=110)
        page.wait_for_timeout(1400)
        page.screenshot(path=str(OUT / "末尾帧.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(1600)

        video = page.video.path()
        ctx.close()
        browser.close()

        if logs:
            print("页面错误：", logs[:5])

    # ---------------------------------------------------------- 转码
    src = Path(video)
    raw = OUT / "数语演示-原始.webm"
    shutil.move(str(src), raw)

    mp4 = OUT / "数语演示.mp4"
    cmd = [
        "ffmpeg", "-y", "-i", str(raw),
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-an", str(mp4),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-1500:])
        raise SystemExit("ffmpeg 转码失败")
    print("成片：", mp4, round(mp4.stat().st_size / 1024 / 1024, 1), "MB")


if __name__ == "__main__":
    main()

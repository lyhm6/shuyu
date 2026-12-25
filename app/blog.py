#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""博客引擎与服务端渲染（engine agent 负责，DOM 契约见 docs/APPLE_CLONE_SPEC.md §2 + §4）。

职责：
  1. 解析 content/posts/*.md —— 手写 front matter（--- 到 ---，key: value，
     tags 支持 [a, b] 方括号形式），markdown 正文用 python-markdown 渲染；
     字段缺失时给默认值（title=文件名、date=文件 mtime、summary=首段前 60 字、tags 空）。
  2. 缓存 —— 单篇按 (slug -> (mtime, parsed))，列表按目录 mtime + 文件 mtime 签名；
     mtime 不变不重解析，开发期改文章即刻生效。
  3. 服务端渲染 —— render_*() 返回完整 HTML 页面字符串，供 FastAPI HTMLResponse 直接返回；
     页面壳按 SPEC §2.1 复刻 apple.com 全局导航/页脚，class 名是硬契约；
     site.js 的钩子全部保证存在：#theme-btn / #prog / .rv / [data-nav] /
     .nav（gnav 带 .nav 别名，供 site.js `header.nav` 兜底命中并加 .scrolled）。
     #year 已删除 —— legal 写死 2026，site.js 判空安全。
  4. 防闪烁 —— <head> 顶部内联小脚本先读 localStorage('site.theme') 或
      prefers-color-scheme，写到 documentElement.dataset.theme（兜底改为 light，SPEC §4）。

公开 API：
    list_posts() -> list[dict]           # slug/title/date/tags/summary/minutes，日期倒序
    get_post(slug) -> dict | None        # 额外含 html（slug 白名单校验，防路径穿越）
    render_home() / render_blog() / render_post(slug)
    render_projects() / render_about() / render_404()   -> str  # 完整页面
"""
from __future__ import annotations

import html as _html
import re
import time
from datetime import date, datetime
from pathlib import Path

import markdown

try:
    from .config import ROOT
except ImportError:  # 独立运行时兜底
    ROOT = Path(__file__).resolve().parent.parent

POSTS_DIR = ROOT / "content" / "posts"

# ---- 站点常量 ----
BRAND = "席润钊"
SITE_DESC = "席润钊的个人站：大数据学习笔记、项目复盘与随笔。"
MD_EXTENSIONS = ["extra", "fenced_code", "codehilite", "toc", "sane_lists"]
MD_CONFIGS = {"codehilite": {"css_class": "codehilite", "guess_lang": False}}

# slug 白名单：仅小写字母/数字/连字符，杜绝 ../ 等路径穿越
_SLUG_RE = re.compile(r"^[a-z0-9-]+$")
# front matter：文件开头 --- 到下一个 ---
_FM_RE = re.compile(r"^\ufeff?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n?", re.S)
_FM_KEY_RE = re.compile(r"^([A-Za-z_][\w-]*)[ \t]*:[ \t]*(.*)$")
_DATE_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})")

# 内联 SVG favicon：深色圆角方块 + 宋体白字「席」，呼应站徽气质（URI 已百分号编码）
_FAVICON = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
    "%3Crect width='64' height='64' rx='14' fill='%2314161A'/%3E"
    "%3Ctext x='32' y='45' font-family='Songti SC,Noto Serif SC,serif' font-size='36'"
    " fill='%23FAF9F7' text-anchor='middle'%3E%E5%B8%AD%3C/text%3E%3C/svg%3E"
)

# 防闪烁内联脚本（SPEC §4）：先于样式与正文执行；Apple 风浅色为默认，兜底 light
_THEME_BOOT = (
    "<script>(function(){try{var t=localStorage.getItem('site.theme');"
    "if(t!=='dark'&&t!=='light'){t='light';}"
    "document.documentElement.setAttribute('data-theme',t);}catch(e){}})();</script>"
)

# 主题按钮两个图标：CSS 按主题显示其一（stroke=currentColor，16px）
_ICON_SUN = (
    '<svg class="i-sun" width="16" height="16" viewBox="0 0 24 24" fill="none"'
    ' stroke="currentColor" stroke-width="2" stroke-linecap="round">'
    '<circle cx="12" cy="12" r="4"/>'
    '<path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41'
    'M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>'
)
_ICON_MOON = (
    '<svg class="i-moon" width="16" height="16" viewBox="0 0 24 24" fill="none"'
    ' stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>'
)

# 项目速览 / 项目页共用的卡片数据（A1 数语卡在项目页带指标小表）
_PROJECT_CARDS: list[dict] = [
    {"no": "A1", "href": "/shuyu", "name": "数语 · 智能问数",
     "desc": "FastAPI + DuckDB + DeepSeek：中文一句话提问，自动写 SQL、出图、给结论。"},
    {"no": "A2", "href": "/showcase", "name": "「数语」产品展示页",
     "desc": "纯手写的产品单页：宋体纸感排版、双主题、零依赖，讲清数语是什么。"},
    {"no": "A3", "href": "/usage", "name": "Token 用量监控",
     "desc": "实时看板：调用次数、token 消耗与耗时分布，把 API 成本花在刀刃上。"},
]
_SHUYU_METRICS: list[tuple[str, str]] = [
    ("数据规模", "160 万行"),
    ("执行准确率", "95.6%"),
    ("平均响应", "2.25s"),
    ("单元测试", "45 项"),
]
_ABOUT_CHIPS: list[str] = ["Python", "FastAPI", "DuckDB", "SQL", "JavaScript",
                           "HTML+CSS", "Docker", "DeepSeek"]

# ---- 缓存 ----
_POST_CACHE: dict[str, tuple[float, dict]] = {}          # slug -> (mtime, parsed)
_LIST_CACHE: tuple[tuple, list[dict]] | None = None      # (dir mtime, 文件签名) -> 列表


def _esc(s: object) -> str:
    """一律转义后再插值，防注入。"""
    return _html.escape(str(s), quote=True)


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


# ---------------------------------------------------------------- front matter
def _parse_tags(raw: str) -> list[str]:
    """tags: [a, b] 或 tags: a, b 都能解析。"""
    v = raw.strip().strip("[]")
    if not v:
        return []
    return [t.strip().strip("\"'") for t in v.split(",") if t.strip()]


def _split_front_matter(text: str) -> tuple[dict[str, str], str]:
    m = _FM_RE.match(text)
    if not m:
        return {}, text
    fields: dict[str, str] = {}
    for line in m.group(1).splitlines():
        km = _FM_KEY_RE.match(line.strip())
        if km:
            fields[km.group(1).lower()] = km.group(2).strip()
    return fields, text[m.end():]


# ---------------------------------------------------------------- markdown 工具
def _plain_text(md_text: str) -> str:
    """去掉 markdown 符号后的纯文本（保留单词间空格，连续空白并一）。"""
    t = re.sub(r"```.*?```", " ", md_text, flags=re.S)          # 围栏代码块
    t = re.sub(r"~~~.*?~~~", " ", t, flags=re.S)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)                 # 图片
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)              # 链接留文字
    t = re.sub(r"`([^`]*)`", r"\1", t)                          # 行内代码
    t = re.sub(r"^\s{0,3}#{1,6}\s+", "", t, flags=re.M)         # 标题 #
    t = re.sub(r"^\s*>+\s?", "", t, flags=re.M)                 # 引用 >
    t = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", t, flags=re.M)  # 列表符号
    t = re.sub(r"^\s*\|(?:[-: ]*\|)+\s*$", " ", t, flags=re.M)  # 表格分隔行
    t = t.replace("|", " ")                                     # 表格竖线
    t = re.sub(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$", " ", t, flags=re.M)  # 分割线
    t = re.sub(r"[*~^]{1,3}", "", t)                            # 强调/删除线符号
    t = re.sub(r"<[^>]+>", " ", t)                              # 内嵌 HTML
    return re.sub(r"\s+", " ", t).strip()


def _read_minutes(md_text: str) -> int:
    """阅读时长 = 纯文本字符数（去空白） / 400 分钟，至少 1 分钟。"""
    n = len(_plain_text(md_text).replace(" ", ""))
    return max(1, round(n / 400))


def _first_paragraph_summary(body_md: str) -> str:
    """缺 summary 时取正文第一个正常段落的前 60 字。"""
    for block in re.split(r"\n\s*\n", body_md):
        b = block.strip()
        if not b:
            continue
        if (b.startswith(("#", ">", "```", "~~~", "|"))
                or re.match(r"^(?:[-*+]|\d+[.)])\s", b)
                or re.match(r"^(?:-{3,}|\*{3,})$", b)):
            continue
        text = _plain_text(b)
        if text:
            return text[:60]
    return ""


# ---------------------------------------------------------------- 解析与缓存
def _parse_post(path: Path) -> dict:
    """解析单篇文章（含渲染 html），按文件 mtime 缓存。"""
    slug = path.stem
    mt = _mtime(path)
    hit = _POST_CACHE.get(slug)
    if hit is not None and hit[0] == mt:
        return hit[1]

    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        raw = ""
    fields, body = _split_front_matter(raw)

    title = fields.get("title") or slug
    m = _DATE_RE.match(fields.get("date", ""))
    if m:
        try:
            date_str = datetime.strptime(m.group(0), "%Y-%m-%d").date().isoformat()
        except ValueError:
            date_str = ""
    else:
        date_str = ""
    if not date_str:  # 非法/缺失回退文件 mtime 的日期
        date_str = date.fromtimestamp(mt or time.time()).isoformat()

    summary = fields.get("summary") or _first_paragraph_summary(body)
    body_html = markdown.markdown(body, extensions=MD_EXTENSIONS,
                                  extension_configs=MD_CONFIGS) if body.strip() else ""
    parsed = {
        "slug": slug,
        "title": title,
        "date": date_str,
        "tags": _parse_tags(fields.get("tags", "")),
        "summary": summary,
        "minutes": _read_minutes(body),
        "html": body_html,
    }
    _POST_CACHE[slug] = (mt, parsed)
    return parsed


def _slim(parsed: dict) -> dict:
    """列表用的瘦身视图（不含 html）。"""
    return {k: parsed[k] for k in ("slug", "title", "date", "tags", "summary", "minutes")}


def list_posts() -> list[dict]:
    """全部文章，按 date 倒序；目录 mtime + 文件 mtime 签名一致时直接回缓存。"""
    global _LIST_CACHE
    if not POSTS_DIR.is_dir():
        return []
    files = sorted(POSTS_DIR.glob("*.md"))
    sig = (_mtime(POSTS_DIR), tuple((p.name, _mtime(p)) for p in files))
    if _LIST_CACHE is not None and _LIST_CACHE[0] == sig:
        return [dict(p) for p in _LIST_CACHE[1]]
    items = [_slim(_parse_post(p)) for p in files]
    items.sort(key=lambda x: (x["date"], x["slug"]), reverse=True)
    _LIST_CACHE = (sig, items)
    return [dict(x) for x in items]


def get_post(slug: str) -> dict | None:
    """按 slug 取单篇（额外含 html）；slug 白名单校验，非法或不存在返回 None。"""
    if not isinstance(slug, str) or not _SLUG_RE.match(slug):
        return None
    path = POSTS_DIR / f"{slug}.md"
    try:
        if not path.is_file() or path.resolve().parent != POSTS_DIR.resolve():
            return None
    except OSError:
        return None
    return dict(_parse_post(path))


# ---------------------------------------------------------------- 日期显示
def _date_dots(iso: str) -> str:
    """列表用（SPEC §2.3）：2026.12.24"""
    m = _DATE_RE.match(iso)
    return f"{m.group(1)}.{int(m.group(2)):02d}.{int(m.group(3)):02d}" if m else _esc(iso)


def _date_cn(iso: str) -> str:
    """文章页用（SPEC §2.4）：2026年12月24日"""
    m = _DATE_RE.match(iso)
    return f"{m.group(1)}年{int(m.group(2))}月{int(m.group(3))}日" if m else _esc(iso)


# ---------------------------------------------------------------- 模板小件
def _tlink(href: str, label: str) -> str:
    """Apple「Learn more ›」式 CTA 链接（SPEC §1/§2）。"""
    return f'<a class="tlink" href="{_esc(href)}">{_esc(label)}<i>›</i></a>'


def _tile_half(tone: str, title: str, sub: str, links: str = "", media: str = "",
               eyebrow: str = "") -> str:
    """首页半宽 tile（SPEC §2.2）：content = h2 标题 + 副标 + tlink 组，media 可选。

    tone 是 "light"/"dark" —— 明暗由内容决定，不随主题翻转（Apple 首页关键特征）。
    eyebrow 是标题上方的红色小字（仿 Apple「NEW」标签）。
    """
    links_html = f'<p class="tile-links">{links}</p>' if links else ""
    eyebrow_html = f'<p class="tile-eyebrow">{_esc(eyebrow)}</p>' if eyebrow else ""
    return (f'<section class="tile tile-half {tone}">'
            f'<div class="tile-content">'
            f'{eyebrow_html}'
            f'<h2 class="tile-headline">{_esc(title)}</h2>'
            f'<p class="tile-subhead">{_esc(sub)}</p>'
            f'{links_html}</div>{media}</section>')


# ---------------------------------------------------------------- 页面骨架
def _layout(title: str, description: str, main: str) -> str:
    """输出完整 HTML 页面，DOM 结构严格按 APPLE_CLONE_SPEC §2.1。

    site.js 钩子：#gnav(.gnav.nav) / #theme-btn / .progress #prog / [data-nav]；
    .nav 别名让 site.js `header.nav || .nav` 兜底命中并加 .scrolled；#year 已删除。
    """
    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="utf-8">
{_THEME_BOOT}
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)}</title>
<meta name="description" content="{_esc(description)}">
<link rel="icon" href="{_FAVICON}">
<link rel="stylesheet" href="/static/site/site.css">
<link rel="stylesheet" href="/static/site/highlight.css">
</head>
<body>
  <nav class="gnav nav" id="gnav"><div class="gnav-inner">
    <a class="gnav-brand" href="/" aria-label="首页">席</a>
    <ul class="gnav-links">
      <li><a href="/" data-nav="home">首页</a></li>
      <li><a href="/blog" data-nav="blog">文章</a></li>
      <li><a href="/projects" data-nav="projects">项目</a></li>
      <li><a href="/about" data-nav="about">关于</a></li>
      <li class="gnav-end"><a href="/shuyu" data-nav="app">数语</a></li>
    </ul>
    <button class="theme-btn" id="theme-btn" aria-label="切换外观">{_ICON_SUN}{_ICON_MOON}</button>
  </div></nav>
  <div class="progress"><i id="prog"></i></div>

  <main class="main">
{main}
  </main>

  <footer class="gfoot"><div class="gfoot-inner">
    <p class="gfoot-note">这一站记录我在大数据专业第一学期的学习、项目与思考。</p>
    <div class="gfoot-cols">
      <div class="gfoot-col"><h4>文章</h4><a href="/blog">全部文章</a><a href="/blog/shuyu-retro">数语复盘</a><a href="/blog/freshman-log">大一随笔</a></div>
      <div class="gfoot-col"><h4>项目</h4><a href="/shuyu">数语 · 产品页</a><a href="/app">数语 · 打开应用</a><a href="/showcase">旧版展示页</a><a href="/usage">Token 监控</a></div>
      <div class="gfoot-col"><h4>关于</h4><a href="/about">关于我</a><a href="/">首页</a></div>
      <div class="gfoot-col"><h4>联系</h4><a href="mailto:1964453702@qq.com">邮箱</a><a href="https://github.com/lyhm6" rel="noopener">GitHub</a></div>
    </div>
    <div class="gfoot-legal"><span>Copyright © 2026 席润钊 · 李雅晟（大数据 2611）</span><span class="gfoot-region">中国大陆</span></div>
  </div></footer>
  <script src="/static/site/site.js"></script>
</body>
</html>
"""


def _proj_card(card: dict, with_metrics: bool = False) -> str:
    """项目卡（SPEC §2.5，沿用旧 class 名，design 重定义样式）；数语卡附指标小表。"""
    metrics = ""
    if with_metrics and card["no"] == "A1":
        rows = "".join(f"<tr><th>{_esc(k)}</th><td>{_esc(v)}</td></tr>"
                       for k, v in _SHUYU_METRICS)
        metrics = f'<table class="proj-metrics"><tbody>{rows}</tbody></table>'
    return (f'<a class="proj-card rv" href="{_esc(card["href"])}">'
            f'<i class="proj-no">{_esc(card["no"])}</i>'
            f'<h3>{_esc(card["name"])}</h3>'
            f'<p>{_esc(card["desc"])}</p>{metrics}'
            f'<span class="tlink">进入<i>›</i></span></a>')


# ---------------------------------------------------------------- 各页面
def render_home() -> str:
    """首页（SPEC §2.2）：hero tile + hero-art，下接固定六格 tile-grid。

    文章数据驱动：第 1 格取 posts[0]；第 3 格优先 slug=freshman-log，
    否则顺延 posts[1]；取不到则降级文案（hero 不受影响）。
    """
    posts = list_posts()
    first = posts[0] if posts else None
    essay = next((p for p in posts if p["slug"] == "freshman-log"), None)
    if essay is None:
        essay = posts[1] if len(posts) > 1 else None
    if essay is first:  # freshman-log 恰好是最新一篇时，另选一篇避免两格重复
        essay = next((p for p in posts[1:] if p is not first), None)

    # 格 1：最新文章（posts[0]），空则降级
    if first is not None:
        tile_latest = _tile_half(
            "light", first["title"], first["summary"],
            _tlink(f'/blog/{first["slug"]}', "阅读"))
    else:
        tile_latest = _tile_half("light", "还没有文章", "第一篇正在路上，先去别处逛逛。")

    # 格 2：数语（深色，链向 /shuyu 产品页与 /app；eyebrow 仿 Apple「NEW」红标）
    tile_shuyu = _tile_half(
        "dark", "数语", "用一句话，读懂数据。",
        _tlink("/shuyu", "了解产品") + _tlink("/app", "打开应用"),
        media=('<div class="tile-media">'
               '<img class="tile-shot" src="/static/assets/app-shot.png" alt="数语界面截图">'
               '</div>'),
        eyebrow="课程项目 · 已上线")

    # 格 3：大一随笔（freshman-log / posts[1]），取不到则降级
    if essay is not None:
        tile_essay = _tile_half(
            "light", essay["title"], essay["summary"],
            _tlink(f'/blog/{essay["slug"]}', "阅读"))
    else:
        tile_essay = _tile_half("light", "还没有随笔", "攒一攒，慢慢写。")

    # 格 4-6：固定文案 + 底部视觉（数字/标签，Apple tile 不留空底）
    n_posts = len(posts)
    tile_notes = _tile_half("light", "学习笔记", "DuckDB、提示词、Text-to-SQL。",
                            _tlink("/blog", "全部文章"),
                            media=f'<div class="tile-media"><p class="tile-stat">'
                                  f'<b>{n_posts} 篇</b><span>2026 年秋冬 · 持续更新</span></p></div>')
    tile_usage = _tile_half("dark", "Token 监控", "每一次调用，都花得明白。",
                            _tlink("/usage", "打开看板"),
                            media='<div class="tile-media"><p class="tile-stat gt">'
                                  '<b>95.6%</b><span>缓存命中 · 平均 2.25 秒</span></p></div>')
    tile_about = _tile_half("light", "关于我", "大数据 2611，在读。",
                            _tlink("/about", "了解更多"),
                            media='<div class="tile-media"><p class="tile-chips">'
                                  '<i>Python</i><i>DuckDB</i><i>FastAPI</i><i>DeepSeek</i></p></div>')

    main = f"""    <section class="tile tile-hero light">
      <div class="tile-content">
        <p class="tile-eyebrow">个人站</p>
        <h1 class="tile-headline">席润钊</h1>
        <p class="tile-subhead">写一点代码，讲一点数据。</p>
        <p class="tile-links">{_tlink("/blog", "读文章")}{_tlink("/shuyu", "了解数语")}</p>
      </div>
      <div class="tile-media hero-art">
        <div class="hero-orb"></div>
        <div class="hero-card">
          <i class="hc-q">成交额最高的前五个品类？</i>
          <i class="hc-a">数码家电 4.82 亿，一骑绝尘。</i>
          <i class="hc-bars"><b style="--h:100%"></b><b style="--h:23%"></b><b style="--h:11%"></b><b style="--h:9%"></b></i>
        </div>
      </div>
    </section>

    <div class="tile-grid">
      {tile_latest}
      {tile_shuyu}
      {tile_essay}
      {tile_notes}
      {tile_usage}
      {tile_about}
    </div>"""
    return _layout(f"{BRAND} · 写一点代码，讲一点数据", SITE_DESC, main)


def render_blog() -> str:
    """文章列表页（SPEC §2.3）：page-band + archive 行，日期显示 YYYY.MM.DD。"""
    posts = list_posts()
    if posts:
        rows = "".join(
            f'<a class="arc-row rv" href="/blog/{_esc(p["slug"])}">'
            f'<time>{_date_dots(p["date"])}</time>'
            f'<span class="arc-title">{_esc(p["title"])}</span>'
            f'<span class="arc-sub">{_esc(p["summary"])}</span>'
            f'<span class="arc-go">阅读<i>›</i></span></a>'
            for p in posts)
    else:
        rows = '<p class="arc-empty">还没有文章，先去写第一篇。</p>'
    main = f"""    <div class="page-band light"><div class="band-in">
      <h1 class="band-title">文章</h1><p class="band-sub">共 {len(posts)} 篇 · 学习笔记与项目复盘</p>
    </div></div>
    <div class="archive light"><div class="archive-in">
      {rows}
    </div></div>"""
    return _layout(f"文章 · {BRAND}", f"{BRAND}的文章列表：学习笔记与项目复盘。", main)


def render_post(slug: str) -> str:
    """文章页（SPEC §2.4，Newsroom 式 story 结构）；slug 非法或文章不存在渲染 404。"""
    post = get_post(slug)
    if post is None:
        return render_404()

    # 倒序列表中的相邻：prev = 时间更早的一篇，next = 时间更晚的一篇
    posts = list_posts()
    idx = next((i for i, p in enumerate(posts) if p["slug"] == post["slug"]), -1)
    prev_p = posts[idx + 1] if 0 <= idx < len(posts) - 1 else None
    next_p = posts[idx - 1] if idx >= 1 else None

    def nav_link(p: dict | None, cls: str, arrow_left: bool) -> str:
        if p is None:
            return '<span class="empty"></span>'
        label = (f'← {p["title"]}' if arrow_left else f'{p["title"]} →')
        return f'<a class="{cls}" href="/blog/{_esc(p["slug"])}">{_esc(label)}</a>'

    tag_txt = " · ".join(post["tags"])
    kicker_txt = f"{tag_txt} · {BRAND}" if tag_txt else BRAND
    main = f"""    <article class="story"><div class="story-in">
      <p class="story-kicker">{_esc(kicker_txt)}</p>
      <h1 class="story-title">{_esc(post["title"])}</h1>
      <p class="story-meta"><time>{_date_cn(post["date"])}</time> · {post["minutes"]} 分钟阅读</p>
      <div class="story-body">
{post["html"]}
      </div>
      <nav class="post-nav">
        {nav_link(prev_p, "prev", True)}
        {nav_link(next_p, "next", False)}
      </nav>
      <p class="post-back"><a href="/blog">全部文章<i>›</i></a></p>
    </div></article>"""
    desc = post["summary"] or SITE_DESC
    return _layout(f"{post['title']} · {BRAND}", desc, main)


def render_projects() -> str:
    """项目页（SPEC §2.5）：page-band 壳 + 三张 proj-card，数语卡带指标小表。"""
    cards = "".join(_proj_card(c, with_metrics=True) for c in _PROJECT_CARDS)
    main = f"""    <div class="page-band light"><div class="band-in">
      <h1 class="band-title">项目</h1><p class="band-sub">课程作业与自建站：从数据到页面，都自己动手。</p>
    </div></div>
    <div class="proj-grid">
      {cards}
    </div>"""
    return _layout(f"项目 · {BRAND}", f"{BRAND}的项目：数语智能问数、产品展示页与 Token 监控。", main)


def render_about() -> str:
    """关于页（SPEC §2.5）：page-band 壳 + about-grid（avatar-tile + 自我介绍 + chips）。"""
    chips = "".join(f'<span class="chip">{_esc(c)}</span>' for c in _ABOUT_CHIPS)
    main = f"""    <div class="page-band light"><div class="band-in">
      <h1 class="band-title">关于我</h1><p class="band-sub">写一点代码，讲一点数据。</p>
    </div></div>
    <div class="about-grid">
      <div class="avatar-tile rv">席</div>
      <div class="about-body rv">
        <p>我是{BRAND}，大数据 2611 在读，方向是<strong>数据工程 × LLM 应用</strong>。</p>
        <p>喜欢把学到的东西写成笔记，也愿意花一个学期从零做一个能用的产品。目前在做数据库、爬虫和大模型应用的功课，偶尔折腾部署和网页。</p>
        <h2>技术栈</h2>
        <div class="chips">{chips}</div>
        <h2>联系</h2>
        <p>GitHub：github.com/lyhm6<br>邮箱：1964453702@qq.com</p>
        <p class="about-note">本站是《大数据导论》结课项目『数语』的延伸。</p>
      </div>
    </div>"""
    return _layout(f"关于 · {BRAND}", f"关于{BRAND}：大数据 2611 在读，方向是数据工程 × LLM 应用。", main)


def render_404() -> str:
    """404 页：走同一 layout，page-band 壳 + 返回首页/全部文章 tlink。"""
    main = """    <div class="page-band light"><div class="band-in">
      <h1 class="band-title">这一页还没写出来</h1>
      <p class="band-sub">地址可能输错了，或者文章被藏起来了。</p>
      <p class="tile-links"><a class="tlink" href="/">返回首页<i>›</i></a><a class="tlink" href="/blog">全部文章<i>›</i></a></p>
    </div></div>"""
    return _layout(f"404 · {BRAND}", "页面不存在。", main)

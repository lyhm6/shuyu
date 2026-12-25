#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""博客引擎与服务端渲染（engine agent 负责，DOM 契约见 docs/SITE_SPEC.md §2/§3）。

职责：
  1. 解析 content/posts/*.md —— 手写 front matter（--- 到 ---，key: value，
     tags 支持 [a, b] 方括号形式），markdown 正文用 python-markdown 渲染；
     字段缺失时给默认值（title=文件名、date=文件 mtime、summary=首段前 60 字、tags 空）。
  2. 缓存 —— 单篇按 (slug -> (mtime, parsed))，列表按目录 mtime + 文件 mtime 签名；
     mtime 不变不重解析，开发期改文章即刻生效。
  3. 服务端渲染 —— render_*() 返回完整 HTML 页面字符串，供 FastAPI HTMLResponse 直接返回；
     class 名 / data-nav / id 与 SPEC 一字不差，交互（主题、进度条、入场动画）由
     /static/site/site.js 负责，本模块只保证元素存在。
  4. 防闪烁 —— <head> 顶部内联小脚本先读 localStorage('site.theme') 或
     prefers-color-scheme，写到 documentElement.dataset.theme（SPEC §4）。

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

# 内联 SVG favicon：深色圆角方块 + 宋体白字「席」，呼应站徽 .mark 气质（URI 已百分号编码）
_FAVICON = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
    "%3Crect width='64' height='64' rx='14' fill='%2314161A'/%3E"
    "%3Ctext x='32' y='45' font-family='Songti SC,Noto Serif SC,serif' font-size='36'"
    " fill='%23FAF9F7' text-anchor='middle'%3E%E5%B8%AD%3C/text%3E%3C/svg%3E"
)

# 防闪烁内联脚本（SPEC §4）：先于样式与正文执行，避免首帧闪白
_THEME_BOOT = (
    "<script>(function(){try{var t=localStorage.getItem('site.theme');"
    "if(t!=='dark'&&t!=='light'){t=(window.matchMedia&&matchMedia"
    "('(prefers-color-scheme: dark)').matches)?'dark':'light';}"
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
    {"no": "A1", "href": "/app", "name": "数语 · 智能问数",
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
    """列表用：2026.12.20"""
    m = _DATE_RE.match(iso)
    return f"{m.group(1)}.{int(m.group(2)):02d}.{int(m.group(3)):02d}" if m else _esc(iso)


def _date_cn(iso: str) -> str:
    """文章页用：2026 年 12 月 20 日"""
    m = _DATE_RE.match(iso)
    return f"{m.group(1)} 年 {int(m.group(2))} 月 {int(m.group(3))} 日" if m else _esc(iso)


# ---------------------------------------------------------------- 页面骨架
def _layout(title: str, description: str, main: str) -> str:
    """输出完整 HTML 页面，DOM 结构严格按 SITE_SPEC §2。"""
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
  <div class="progress"><i id="prog"></i></div>

  <header class="nav">
    <div class="nav-inner wrap">
      <a class="brand" href="/"><span class="mark">席</span><span class="brand-name">{BRAND} <em>XIRUNZHAO</em></span></a>
      <nav class="nav-links">
        <a href="/blog" data-nav="blog">文章</a>
        <a href="/projects" data-nav="projects">项目</a>
        <a href="/about" data-nav="about">关于</a>
        <a class="nav-cta" href="/app" data-nav="app">数语 →</a>
      </nav>
      <button class="theme-btn" id="theme-btn" aria-label="切换主题">{_ICON_SUN}{_ICON_MOON}</button>
    </div>
  </header>

  <main>
{main}
  </main>

  <footer class="site-foot">
    <div class="wrap foot-grid">
      <div class="foot-brand"><span class="mark">席</span> {BRAND} · 个人站</div>
      <div class="foot-links">
        <a href="/blog">文章</a><a href="/projects">项目</a><a href="/about">关于</a><a href="/app">数语</a>
      </div>
      <div class="foot-copy">© <span id="year">2026</span> {BRAND} · 大数据 2611</div>
    </div>
  </footer>
  <script src="/static/site/site.js"></script>
</body>
</html>
"""


def _post_row(p: dict) -> str:
    """列表行（SPEC §3.1 样式），date 显示为 YYYY.MM.DD。"""
    tags = " ".join(p["tags"])
    return (f'<a class="post-row rv" href="/blog/{_esc(p["slug"])}">'
            f'<time>{_date_dots(p["date"])}</time>'
            f'<span class="post-row-title">{_esc(p["title"])}</span>'
            f'<span class="post-row-tags">{_esc(tags)}</span>'
            f'<span class="post-row-arrow">→</span></a>')


def _proj_card(card: dict, with_metrics: bool = False) -> str:
    """项目卡（SPEC §3.1 结构）；数语卡在项目页附指标小表。"""
    metrics = ""
    if with_metrics and card["no"] == "A1":
        rows = "".join(f"<tr><th>{_esc(k)}</th><td>{_esc(v)}</td></tr>"
                       for k, v in _SHUYU_METRICS)
        metrics = f'<table class="proj-metrics"><tbody>{rows}</tbody></table>'
    return (f'<a class="proj-card rv" href="{_esc(card["href"])}">'
            f'<i class="proj-no">{_esc(card["no"])}</i>'
            f'<h3>{_esc(card["name"])}</h3>'
            f'<p>{_esc(card["desc"])}</p>{metrics}'
            f'<span>进入 →</span></a>')


# ---------------------------------------------------------------- 各页面
def render_home() -> str:
    """首页（SPEC §3.1）：hero + 最新文章（首篇 feat，其余列表）+ 项目速览。"""
    posts = list_posts()

    if posts:
        first = posts[0]
        tags_str = " ".join(first["tags"])
        feat = (f'<a class="feat rv" href="/blog/{_esc(first["slug"])}">'
                f'<i class="feat-num">01</i>'
                f'<div class="feat-body">'
                f'<h3 class="feat-title">{_esc(first["title"])}</h3>'
                f'<p class="feat-summary">{_esc(first["summary"])}</p>'
                f'<div class="feat-meta">{_date_dots(first["date"])} · '
                f'{first["minutes"]} 分钟 · {_esc(tags_str)}</div>'
                f'</div>'
                f'<span class="feat-go">阅读 →</span></a>')
        rest = posts[1:]
    else:
        feat = ""
        rest = []

    if rest:
        post_list = ('<div class="post-list">'
                     + "".join(_post_row(p) for p in rest) + "</div>")
    elif posts:  # 只有 1 篇时不出列表
        post_list = ""
    else:
        post_list = '<p class="empty-note rv">还没有文章，先去写第一篇。</p>'

    main = f"""    <section class="hero">
      <div class="wrap">
        <p class="kicker rv">DATA × CODE · ZHENGZHOU · 2026</p>
        <h1 class="display rv">写一点代码，<br>讲一点<em>数据</em>。</h1>
        <p class="lede rv">我是{BRAND}，大数据专业大一学生。<br>这里放我的学习笔记、项目复盘和一些随笔。</p>
        <div class="hero-actions rv">
          <a class="btn solid" href="/blog">读文章</a>
          <a class="btn ghost" href="/app">试试「数语」→</a>
        </div>
      </div>
    </section>

    <section class="sec">
      <div class="wrap">
        <div class="sec-head rv"><span class="sec-no">01</span><span class="sec-line"></span><span class="sec-name">最新文章</span></div>
        {feat}
        {post_list}
      </div>
    </section>

    <section class="sec sec-alt">
      <div class="wrap">
        <div class="sec-head rv"><span class="sec-no">02</span><span class="sec-line"></span><span class="sec-name">项目速览</span></div>
        <div class="proj-grid">
          {"".join(_proj_card(c) for c in _PROJECT_CARDS)}
        </div>
      </div>
    </section>"""
    return _layout(f"{BRAND} · 写一点代码，讲一点数据", SITE_DESC, main)


def render_blog() -> str:
    """文章列表页（SPEC §3.2），按日期倒序。"""
    posts = list_posts()
    if posts:
        listing = ('<div class="wrap"><div class="post-list">'
                   + "".join(_post_row(p) for p in posts) + "</div></div>")
    else:
        listing = ('<div class="wrap">'
                   '<p class="empty-note rv">还没有文章，先去写第一篇。</p></div>')
    main = f"""    <section class="page-head"><div class="wrap">
      <p class="kicker">ALL WRITINGS</p>
      <h1 class="display small">文章</h1>
      <p class="lede">共 {len(posts)} 篇 · 学习笔记与随笔</p>
    </div></section>
    {listing}"""
    return _layout(f"文章 · {BRAND}", f"{BRAND}的文章列表：学习笔记与随笔。", main)


def render_post(slug: str) -> str:
    """文章页（SPEC §3.3）；slug 非法或文章不存在渲染 404。"""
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

    kicker = " ".join(post["tags"])
    kicker_html = f'<p class="kicker">{_esc(kicker)}</p>' if kicker else ""
    main = f"""    <article class="post">
      <div class="wrap-narrow">
        <div class="post-head">
          {kicker_html}
          <h1 class="post-title">{_esc(post["title"])}</h1>
          <div class="post-meta"><time>{_date_cn(post["date"])}</time><span>·</span><span>{post["minutes"]} 分钟</span></div>
        </div>
        <div class="post-body">
{post["html"]}
        </div>
        <nav class="post-nav">
          {nav_link(prev_p, "prev", True)}
          {nav_link(next_p, "next", False)}
        </nav>
        <p class="post-back"><a href="/blog">← 全部文章</a></p>
      </div>
    </article>"""
    desc = post["summary"] or SITE_DESC
    return _layout(f"{post['title']} · {BRAND}", desc, main)


def render_projects() -> str:
    """项目页（SPEC §3.4）：三张大卡，数语卡带指标小表。"""
    cards = "".join(_proj_card(c, with_metrics=True) for c in _PROJECT_CARDS)
    main = f"""    <section class="page-head"><div class="wrap">
      <p class="kicker">PROJECTS</p>
      <h1 class="display small">项目</h1>
      <p class="lede">课程作业与自建站：从数据到页面，都自己动手。</p>
    </div></section>
    <section class="sec"><div class="wrap"><div class="proj-grid">
      {cards}
    </div></div></section>"""
    return _layout(f"项目 · {BRAND}", f"{BRAND}的项目：数语智能问数、产品展示页与 Token 监控。", main)


def render_about() -> str:
    """关于页（SPEC §3.4）：avatar-tile + 自我介绍 + 技术 chips + 联系方式。"""
    chips = "".join(f'<span class="chip">{_esc(c)}</span>' for c in _ABOUT_CHIPS)
    main = f"""    <section class="page-head"><div class="wrap">
      <p class="kicker">ABOUT</p>
      <h1 class="display small">关于我</h1>
      <p class="lede">写一点代码，讲一点数据。</p>
    </div></section>
    <section class="sec"><div class="wrap about-grid">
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
    </div></section>"""
    return _layout(f"关于 · {BRAND}", f"关于{BRAND}：大数据 2611 在读，方向是数据工程 × LLM 应用。", main)


def render_404() -> str:
    """404 页：简单结构 + 返回首页。"""
    main = """    <section class="sec"><div class="wrap">
      <p class="kicker">404 · NOT FOUND</p>
      <h1 class="display small">这一页还没写出来</h1>
      <p class="lede">地址可能输错了，或者文章被藏起来了。</p>
      <div class="hero-actions">
        <a class="btn solid" href="/">返回首页</a>
        <a class="btn ghost" href="/blog">全部文章 →</a>
      </div>
    </div></section>"""
    return _layout(f"404 · {BRAND}", "页面不存在。", main)

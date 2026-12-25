# 个人网站 SITE_SPEC（HTML / CSS / JS 契约）

三个并行任务共读本文件：**site.css（设计）**、**site.js（交互）**、**app/blog.py（引擎模板）**。
任何人不得改本文件；如契约不够用，在自己的产出里加，不要动别人的文件。

## 0. 总原则

- 气质：editorial 纸质杂志感，参考 `shuyu/web/showcase.css` 的审美（宋体大标题、发丝线、大量留白、单一强调色），但这是**个人网站**，不是产品页。
- 零依赖：纯 CSS + 原生 JS，不引框架、不引外部字体/图标（图标用内联 SVG）。
- 双主题：`html[data-theme="dark"]` 覆盖 CSS 变量即可切换，所有颜色必须走变量。
- 响应式断点：1100px / 720px。

## 1. 设计令牌（CSS 变量，:root 与 [data-theme=dark] 各一套）

```
--bg        亮 #FAF9F7 / 暗 #0D0F12
--surface   亮 #FFFFFF / 暗 #14171B
--ink       亮 #14161A / 暗 #EDEDEA
--ink-2     亮 #33383F / 暗 #C9CCD1
--muted     亮 #6E7278 / 暗 #9AA0A8
--faint     亮 #A3A7AD / 暗 #6E7278
--line      亮 #E7E5E0 / 暗 #262A30
--line-2    亮 #DBD9D3 / 暗 #343941
--accent    亮 #1A5CE0 / 暗 #6E9BFF
--accent-soft 亮 #F2F5FD / 暗 rgba(110,155,255,.10)
--serif  "Songti SC","Noto Serif SC","Source Han Serif SC","STSong","SimSun",serif
--sans   "Inter","PingFang SC","Hiragino Sans GB","Microsoft YaHei",-apple-system,sans-serif
--mono   "SF Mono","JetBrains Mono",Menlo,Consolas,monospace
```

## 2. 页面骨架（blog.py 输出的结构，class 名不得改）

```html
<html lang="zh-CN">            <!-- <head> 里 link 两个样式：
      /static/site/site.css  与 /static/site/highlight.css -->
<body>
  <div class="progress"><i id="prog"></i></div>

  <header class="nav">
    <div class="nav-inner wrap">
      <a class="brand" href="/"><span class="mark">席</span><span class="brand-name">席润钊 <em>XIRUNZHAO</em></span></a>
      <nav class="nav-links">
        <a href="/blog" data-nav="blog">文章</a>
        <a href="/projects" data-nav="projects">项目</a>
        <a href="/about" data-nav="about">关于</a>
        <a class="nav-cta" href="/app" data-nav="app">数语 →</a>
      </nav>
      <button class="theme-btn" id="theme-btn" aria-label="切换主题">
        <svg class="i-sun" ...></svg><svg class="i-moon" ...></svg>
      </button>
    </div>
  </header>

  <main>
    <!-- 各页面内容，见 §3 -->
  </main>

  <footer class="site-foot">
    <div class="wrap foot-grid">
      <div class="foot-brand"><span class="mark">席</span> 席润钊 · 个人站</div>
      <div class="foot-links">
        <a href="/blog">文章</a><a href="/projects">项目</a><a href="/about">关于</a><a href="/app">数语</a>
      </div>
      <div class="foot-copy">© <span id="year">2026</span> 席润钊 · 大数据 2611</div>
    </div>
  </footer>
  <script src="/static/site/site.js"></script>
</body></html>
```

`layout()` 的签名与占位由 blog.py 决定；上面是渲染后的 DOM 契约。

## 3. 各页内容结构

### 3.1 首页 `/`（render_home）

```html
<section class="hero">
  <div class="wrap">
    <p class="kicker rv">DATA × CODE · ZHENGZHOU · 2026</p>
    <h1 class="display rv">写一点代码，<br>讲一点<em>数据</em>。</h1>
    <p class="lede rv">我是席润钊，大数据专业大一学生。<br>这里放我的学习笔记、项目复盘和一些随笔。</p>
    <div class="hero-actions rv">
      <a class="btn solid" href="/blog">读文章</a>
      <a class="btn ghost" href="/app">试试「数语」→</a>
    </div>
  </div>
</section>

<section class="sec">
  <div class="wrap">
    <div class="sec-head rv"><span class="sec-no">01</span><span class="sec-line"></span><span class="sec-name">最新文章</span></div>
    <a class="feat rv" href="/blog/{slug}">
      <i class="feat-num">01</i>
      <div class="feat-body">
        <h3 class="feat-title">{title}</h3>
        <p class="feat-summary">{summary}</p>
        <div class="feat-meta">{date} · {minutes} 分钟 · {tags}</div>
      </div>
      <span class="feat-go">阅读 →</span>
    </a>
    <div class="post-list">
      <!-- 其余文章，每行： -->
      <a class="post-row rv" href="/blog/{slug}">
        <time>{YYYY.MM.DD}</time>
        <span class="post-row-title">{title}</span>
        <span class="post-row-tags">{tag1} {tag2}</span>
        <span class="post-row-arrow">→</span>
      </a>
    </div>
  </div>
</section>

<section class="sec sec-alt">   <!-- 项目速览，3 张 .proj-card -->
  ... 数语智能体(/app) · 产品展示页(/showcase) · Token 监控(/usage)
  卡片结构：<a class="proj-card rv"><i class="proj-no">A1</i><h3>..</h3><p>..</p><span>进入 →</span></a>
</section>
```

### 3.2 文章列表 `/blog`（render_blog）

```html
<section class="page-head"><div class="wrap">
  <p class="kicker">ALL WRITINGS</p>
  <h1 class="display small">文章</h1>
  <p class="lede">共 {n} 篇 · 学习笔记与随笔</p>
</div></section>
<div class="wrap"><div class="post-list">
  <!-- .post-row 同 3.1，按日期倒序 -->
</div></div>
```

### 3.3 文章页 `/blog/{slug}`（render_post）

```html
<article class="post">
  <div class="wrap-narrow">
    <div class="post-head">
      <p class="kicker">{tags 空格连接}</p>
      <h1 class="post-title">{title}</h1>
      <div class="post-meta"><time>{2026 年 12 月 20 日}</time><span>·</span><span>{minutes} 分钟</span></div>
    </div>
    <div class="post-body">   <!-- markdown 渲染结果放这里 -->
      <h2 id="...">..</h2><p>..</p><pre class="codehilite"><code>..</code></pre>
      <blockquote>..</blockquote><table>..</table><ul><li>..</li></ul>
    </div>
    <nav class="post-nav">
      <a class="prev" href="/blog/{prev}">← {prev.title}</a>
      <a class="next" href="/blog/{next}">{next.title} →</a>
    </nav>
    <p class="post-back"><a href="/blog">← 全部文章</a></p>
  </div>
</article>
```

### 3.4 项目 `/projects` 与 关于 `/about`

- projects：`.page-head` + 3 个 `.proj-card` 大卡（数语 / 展示页 / Token 监控），数语卡带指标小表（160 万行、95.6%、2.25s）。
- about：`.page-head` + `.about-grid`：左 `.avatar-tile`（大号宋体「席」字方块），右 `.about-body`（自我介绍、技术清单 `.chip` 组、联系方式）。

## 4. 交互契约（site.js 负责，blog.py 保证元素存在）

- `#theme-btn`：点击切 `html[data-theme]`，存 `localStorage('site.theme')`；首帧在 `<head>` 内联脚本先读取避免闪白（blog.py 负责内联）。
- `.progress #prog`：滚动进度条，`scaleX(0→1)`。
- `.rv`：进入视口加 `.in`（IntersectionObserver，一次性）。
- `.nav`：页面滚动后加 `.scrolled`（加底边线/背景）。
- `#year`：填当前年份。
- 按 `location.pathname` 给 `[data-nav]` 加 `.active`。

## 5. 排版细节（site.css 必须覆盖）

- `.display`：serif，clamp(44px, 7vw, 84px)，行高 1.12，字距 -.03em；`em` 用 accent 色 + 底部衬一条 8px 半透明 highlight。
- `.post-body`：serif 15.5px/1.95；首段首字下沉（::first-letter 3 行高 serif accent）；h2 上方 2.2em 带小圆点；blockquote 左侧 2px accent 竖线 + serif 斜体；表格发丝线；`pre` 圆角 10px、横向滚动、13px mono。
- `.post-row`：grid `88px 1fr auto 24px`，行高 56px，hover 时标题变 accent、箭头右移 4px、整行左侧出现 2px accent 竖线（padding 补偿防抖动）。
- 所有过渡 160–260ms cubic-bezier(.16,1,.3,1)。
- 暗色下 `.mark`、按钮、代码块对比度自查。

## 6. 文件归属（写权限）

| 文件 | 负责人 |
|---|---|
| `shuyu/web/site/site.css` | design agent |
| `shuyu/web/site/site.js` | interact agent |
| `shuyu/app/blog.py` | engine agent |
| `shuyu/content/posts/*.md` | blog-writer（已在写） |
| `shuyu/app/main.py`、`web/*.html` 链接、Dockerfile、tests | lead（我） |

`highlight.css`（pygments 生成）由 lead 负责，blog.py 里照常 link 即可。

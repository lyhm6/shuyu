# 主站 Apple 复刻 SPEC v3（apple.com 首页级 DOM 契约）

两个并行任务共读本文件：**engine**（重写 `shuyu/app/blog.py`）与 **design**（重写 `shuyu/web/site/site.css`）。
`site.js` 已存在且不改（它依赖的只有 `#theme-btn / #prog / .rv / [data-nav] / header.nav+.scrolled`，新 DOM 必须保留这些钩子）。
真实参考源码在 `/tmp/apple_home.html`、`/tmp/apple_home.css`、`/tmp/apple_nav.css`（可读取对照，但**禁止直接复制 Apple 的类名体系以外的资产/图片/文案**，我们复刻的是布局与排版系统）。

## 0. 目标

主站 = apple.com 首页的复刻质感：浅色为默认（`#f5f5f7` 底 + 白/黑 tile 交替），
44px 毛玻璃全局导航，全宽 hero tile + 双列 tile 网格，Apple 字号阶梯，页脚多栏小字。
`/shuyu` 产品页（iPhone 式）已存在，主站用一张深色 tile 链过去即可。**默认主题改为 light**
（engine 里 `_THEME_BOOT` 的兜底从 'dark' 改回 'light'）。

## 1. Apple 设计 DNA（design 必须逐项采用，数值来自 /tmp 源码）

**字体栈**（Apple zh-CN 实测）：
```
--font-text: "SF Pro SC","SF Pro Text","SF Pro Icons","PingFang SC","Helvetica Neue","Helvetica","Arial",sans-serif;
--font-display: "SF Pro Display","SF Pro SC","PingFang SC","Helvetica Neue",sans-serif;
```
正文 **17px / 1.4705882353 / -.022em**（Apple 的 body 就是 17px，不是 13/14）。

**字号阶梯**（display 字族，weight 600，行高≈1.07-1.13）：
56 / 48 / 40 / 32 / 28 / 24 / 21px；字距：≥40px 用 -.005em，28-32 用 -.01em，21-24 用 -.015em，17 用 -.022em。
tile 标题 = 40px（移动 28px），tile 副标 = 21px（移动 19px，weight 400，色 --secondary）。

**颜色**（亮/暗两套）：
```
light: --bg #f5f5f7; --tile-light #fff; --tile-dark #000; --ink #1d1d1f; --secondary #6e6e73;
       --link #0066cc; --btn #0071e3; --btn-hover #0077ed; --hairline rgba(0,0,0,.08); --nav-bg rgba(251,251,253,.8)
dark:  --bg #000; --tile-light #1d1d1f; --tile-dark #000; --ink #f5f5f7; --secondary #86868b;
       --link #2997ff; --btn #0071e3; --hairline rgba(255,255,255,.12); --nav-bg rgba(0,0,0,.72)
```
tile 的明暗是**内容决定的**（`.tile.dark` 永远黑底白字，`.tile.light` 永远白/灰底深字），
不随主题翻转——这是 Apple 首页的关键特征。只有页面底、导航、页脚、文章页随主题。

**导航**（globalnav 复刻）：fixed 高 44px；`backdrop-filter:saturate(180%) blur(20px)`；
内容 max-width 1024px 居中；链接 12px、weight 400、字距 -.01em、色 --nav-color（亮 #1d1d1f α.8）；
hover 变实色；两端：左 brand「席」12px、右主题钮 + 「数语」链接。滚动后 `.scrolled` 加底发丝线。

**CTA 链接**（Apple 的 "Learn more >"）：17px --link，`i` 是细 chevron「›」，hover 下划线。
**按钮**（.button）：pill `border-radius:980px`，17px，padding 12px 22px，min-width 60px，
--btn 底白字；hover 提亮；ghost 版为 --link 字无底。

**页脚**（globalfooter 复刻）：--bg 底、顶 hairline；第一行 12px --secondary 一句「结论」；
然后 4 栏 12px 链接列（文章/项目/数语/联系 各列 3-5 条）；底行 12px：版权 + 「中国」样式地区。
链接 hover 下划线。

## 2. 新 DOM 契约（engine 输出；class 名是硬契约）

### 2.1 布局壳（所有页面共用 layout()）

```html
<nav class="gnav" id="gnav"><div class="gnav-inner">
  <a class="gnav-brand" href="/" aria-label="首页">席</a>
  <ul class="gnav-links">
    <li><a href="/" data-nav="home">首页</a></li>
    <li><a href="/blog" data-nav="blog">文章</a></li>
    <li><a href="/projects" data-nav="projects">项目</a></li>
    <li><a href="/about" data-nav="about">关于</a></li>
    <li class="gnav-end"><a href="/shuyu" data-nav="app">数语</a></li>
  </ul>
  <button class="theme-btn" id="theme-btn" aria-label="切换外观">（sun/moon 两个内联SVG，沿用现有 _ICON_SUN/_ICON_MOON）</button>
</div></nav>
<div class="progress"><i id="prog"></i></div>
<main class="main"> …页面内容… </main>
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
```
head 保留：charset/viewport/title/description、site.css+highlight.css link、favicon、防闪烁脚本（兜底改 light）、`#year` 不需要了（legal 写死 2026 即可，site.js 判空不报错）。
body 上保留 site.js 依赖：`.progress #prog`、`.rv`、`[data-nav]`、`header.nav` 不存在时 site.js 的 `.nav` 兜底也找不到——**保留一个 `class="nav"` 别名**：`<nav class="gnav nav" id="gnav">`。

### 2.2 首页 render_home（apple.com 首页式 tile 堆叠）

```html
<section class="tile tile-hero light">
  <div class="tile-content">
    <h1 class="tile-headline">席润钊</h1>
    <p class="tile-subhead">写一点代码，讲一点数据。</p>
    <p class="tile-links">
      <a class="tlink" href="/blog">读文章<i>›</i></a>
      <a class="tlink" href="/shuyu">了解数语<i>›</i></a>
    </p>
  </div>
  <div class="tile-media hero-art">
    <div class="hero-orb"></div>          <!-- CSS 渐变光球，替代产品图 -->
    <div class="hero-card">               <!-- 迷你“界面”卡：三行假对话 -->
      <i class="hc-q">成交额最高的前五个品类？</i>
      <i class="hc-a">数码家电 4.82 亿，一骑绝尘。</i>
      <i class="hc-bars"><b style="--h:100%"></b><b style="--h:23%"></b><b style="--h:11%"></b><b style="--h:9%"></b></i>
    </div>
  </div>
</section>

<div class="tile-grid">
  <!-- 每格：<section class="tile tile-half light|dark" > 同 tile-content 结构（h2 标题+副标+links），
       可选 tile-media。固定 6 格顺序： -->
  1 light  最新文章：标题=posts[0].title 副标=summary links=阅读›(/blog/slug)
  2 dark   数语：「数语」/「用一句话，读懂数据。」/ 了解产品›(/shuyu) + 打开应用›(/app)；media 用 app-shot.png 缩小版（img src=/static/assets/app-shot.png class=tile-shot）
  3 light  大一随笔（posts 里 freshman-log，若存在）：标题/副标/阅读›
  4 light  学习笔记：「DuckDB、提示词、Text-to-SQL。」/ 全部文章›(/blog)
  5 dark   Token 监控：「每一次调用，都花得明白。」/ 打开看板›(/usage)
  6 light  关于我：「大数据 2611，在读。」/ 了解更多›(/about)
</div>
```

### 2.3 文章列表 `/blog`

```html
<div class="page-band light"><div class="band-in">
  <h1 class="band-title">文章</h1><p class="band-sub">共 {n} 篇 · 学习笔记与项目复盘</p>
</div></div>
<div class="archive light"><div class="archive-in">
  <a class="arc-row rv" href="/blog/{slug}"><time>2026.12.24</time>
    <span class="arc-title">{title}</span><span class="arc-sub">{summary}</span>
    <span class="arc-go">阅读<i>›</i></span></a> …
</div></div>
```

### 2.4 文章页 `/blog/{slug}`（Apple Newsroom 文章质感）

```html
<article class="story"><div class="story-in">
  <p class="story-kicker">{tags} · 席润钊</p>
  <h1 class="story-title">{title}</h1>
  <p class="story-meta">{2026年12月24日} · 分钟阅读</p>
  <div class="story-body"> …markdown… </div>
  <nav class="post-nav">（保留 prev/next 结构与 class）</nav>
  <p class="post-back"><a href="/blog">全部文章<i>›</i></a></p>
</div></article>
```
story-body 排版：17px/1.65 --ink-2；h2 28px/600；p 间距 1.2em；blockquote 21px --secondary 左 3px --link 条；
pre 圆角 18px 底 #1d1d1f（亮主题下也深底，Apple code 风格）白字 14px；table 发丝线圆角容器；
img 圆角。**首段**（`.story-body > p:first-child`）21px --ink。

### 2.5 projects / about

- projects：`.page-band light` + 三张 `.proj-card`（沿用旧 class 名，design 重定义样式：白卡 radius 28px、
  图区/标题 28px/副标 17px/tlink）。数语卡链向 /shuyu。
- about：`.page-band` + `.about-grid`（沿用 class；avatar-tile 改 120px 圆角 28 渐变底白「席」；chips 胶囊）。

## 3. design 附加要求

1. 全部颜色走 §1 变量；tile 的 `.tile.dark` 内部局部覆盖 --ink/--secondary/--hairline（作用域变量），
   组件规则只引用变量——这是 Apple 的做法。
2. 动效克制：`.rv` translateY(22px)+opacity 0 → 700ms ease；tile hover（仅 half-tile 的卡感）无位移，
   只有 tlink hover 下划线——Apple 首页 tile 不悬浮。
3. hero-art：orb = radial-gradient 蓝紫大光球 blur(60px) opacity .55，绝对居中偏下；
   .hero-card 白卡（暗色 #1d1d1f）radius 24px 阴影 `0 24px 64px rgba(0,0,0,.18)`，宽 min(520px,86vw)，
   内部三行：hc-q 右对齐蓝底白字胶囊、hc-a 左对齐灰底深字胶囊、hc-bars 四根渐变柱高 calc(var(--h)*44px)；
   整卡 `transform: perspective(1200px) rotateX(6deg)` 微透视。
4. 响应式：1024 以下 tile-grid 单列、headline 收 32px；720 以下 gnav-links 横向滚动（隐藏滚动条）、
   hero 100svh 保底 560px。
5. 打印/无障碍：focus-visible 2px --link 环；`prefers-reduced-motion` 关动画。
6. 旧 site.css 整文件覆盖；确保新 DOM 用到的每个 class 都有规则；site.js 的钩子
   （#theme-btn/#prog/.rv/[data-nav]/.nav.scrolled）样式必须存在。

## 4. engine 附加要求

1. 公开 API 签名不变：list_posts/get_post/render_home/render_blog/render_post/render_projects/render_about/render_404。
2. `_THEME_BOOT` 兜底 'light'；favicon/描述沿用；html lang zh-CN。
3. 文章数据驱动：首页 1/3 格取 posts[0] 与 slug=freshman-log（不存在则顺延 posts[1]）；
   posts 为空时 hero 不变，grid 里文章格降级为「还没有文章」文案，archive 显示空态。
4. 转义规则不变；markdown 扩展不变；缓存不变。
5. 测试兼容：`/` 含「席润钊」；`/blog` 含「文章」；`/blog/{slug}` 含标题；`/about` 含「大数据 2611」；
   `/projects` 含「数语」；`/` 含 `href="/shuyu"`。
6. 完成后自测：`../.venv/bin/python -c "from app import blog; [print(len(blog.render_x())) for ...]"` 全函数跑通。

## 5. 归属

| 文件 | 负责人 |
|---|---|
| `shuyu/app/blog.py`（重写） | engine agent |
| `shuyu/web/site/site.css`（重写） | design agent |
| site.js / shuyu.* / main.py / 验收 / 提交 | lead |

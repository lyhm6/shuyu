# /shuyu 产品页 SPEC（Apple 产品页级 DOM 契约）

三个并行任务共读本文件：**shuyu-html**（写 `web/shuyu.html`）、**shuyu-css**（写 `web/site/shuyu.css`）、**shuyu-js**（写 `web/site/shuyu.js`）。
class/id 名是硬契约，一字不差。视觉规格见 §3/§4。

## 0. 页面定位

Apple 产品页质感（对标 iPhone/Mac 官网产品页）：纯黑大 hero、滚动叙事、
巨型数字、玻璃卡片、渐变文字、克制的蓝 #2997FF 强调色。页面为**固定深色**
（产品页不跟随主题切换，不做主题按钮）。静态单文件，无框架、无外部资源，
图片仅用已有 `/static/assets/app-shot.png`（2880×1760 的产品界面截图）。

## 1. HTML 骨架（shuyu-html 按此结构誊写并润色文案，顺序与 class 不得改）

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>数语 - 用一句话，读懂数据</title>
<meta name="description" content="数语：自然语言数据分析智能体。FastAPI + DuckDB + DeepSeek，160 万行数据，中文提问直接出图表与结论。">
<link rel="stylesheet" href="/static/site/shuyu.css">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><rect width='100' height='100' rx='24' fill='%23000'/><path d='M30 64V44M50 64V32M70 64V52' stroke='white' stroke-width='9' stroke-linecap='round'/></svg>">
</head>
<body>

<div class="pgr"><i id="pgrBar"></i></div>

<header class="pn" id="pn">
  <div class="pn-in">
    <a class="pn-brand" href="/"><span class="pn-mark">席</span>个人站</a>
    <nav class="pn-links">
      <a href="#overview">概览</a><a href="#features">功能</a><a href="#performance">性能</a>
      <a href="#specs">技术规格</a>
    </nav>
    <a class="pn-cta" href="/app">打开数语</a>
  </div>
</header>

<main>

<!-- ① HERO 黑幕 -->
<section class="ph" id="overview">
  <p class="ph-kicker rv">全新</p>
  <h1 class="ph-title rv">数语</h1>
  <p class="ph-tag rv">用一句话，读懂数据。</p>
  <p class="ph-sub rv">不用写 SQL。你问，它查，它画，它解释。</p>
  <div class="ph-links rv">
    <a class="plink" href="/app">打开数语 <i>›</i></a>
    <a class="plink dim" href="/showcase">观看演示 <i>›</i></a>
  </div>
  <div class="ph-visual" id="heroVisual">
    <div class="ph-frame" id="heroFrame">
      <div class="ph-chrome"><i></i><i></i><i></i><span>shuyu.app</span></div>
      <img src="/static/assets/app-shot.png" alt="数语界面" id="heroShot">
    </div>
  </div>
</section>

<!-- ② 陈述段（浅灰幕） -->
<section class="pst" id="story">
  <div class="pst-in">
    <p class="pst-line rv">数据，不该只属于会写 SQL 的人。</p>
    <p class="pst-line rv">所以我们把<b class="gt">查询、图表和结论</b>，藏进了一句普通话里。</p>
    <p class="pst-line rv">160 万行经营明细，<b class="gt">2 秒</b>给你答案。</p>
  </div>
</section>

<!-- ③ 功能瓷砖（黑幕） -->
<section class="pft" id="features">
  <div class="pft-head">
    <h2 class="sec-title rv">强大，<span class="gt2">每一步都可审计</span>。</h2>
  </div>
  <div class="tiles">
    <article class="tile rv"><div class="tile-art">【内联SVG：靶心=意图识别】</div>
      <h3>听得懂。</h3><p>意图识别 + 多轮改写。<br>「那 11 月呢」它也懂。</p></article>
    <article class="tile rv"><div class="tile-art">【内联SVG：语义层=三层堆叠】</div>
      <h3>语义层。</h3><p>表结构、指标口径、同义词与示例，<br>BM25 精准召回，只喂必要的上下文。</p></article>
    <article class="tile rv"><div class="tile-art">【内联SVG：盾牌】</div>
      <h3>安全网关。</h3><p>单语句、只读、表名白名单、危险函数黑名单。<br>模型可能出错，系统不会失控。</p></article>
    <article class="tile rv"><div class="tile-art">【内联SVG：自愈=循环箭头】</div>
      <h3>执行自愈。</h3><p>SQL 报错原样回灌给模型，<br>最多两轮自动重写。</p></article>
    <article class="tile rv"><div class="tile-art">【内联SVG：图表柱】</div>
      <h3>自动选图。</h3><p>按结果形态选 KPI / 折线 / 柱状 / 饼图 / 散点，<br>点图还能下钻。</p></article>
    <article class="tile rv"><div class="tile-art">【内联SVG：上传=托盘箭头】</div>
      <h3>换数据即用。</h3><p>上传任意 CSV / Excel，自动剖析字段、<br>生成语义层，不改一行代码。</p></article>
  </div>
</section>

<!-- ④ 性能巨幕（黑幕，数字滚动） -->
<section class="ppf" id="performance">
  <h2 class="sec-title rv">快，是一种<span class="gt">底气</span>。</h2>
  <div class="ppf-grid">
    <div class="ppf-cell rv"><b><span data-count="160" data-suffix=" 万行">0</span></b><span>经营明细，实时聚合</span></div>
    <div class="ppf-cell rv"><b><span data-count="2" data-suffix=" ms">0</span></b><span>全表扫描，DuckDB 列式引擎</span></div>
    <div class="ppf-cell rv"><b><span data-count="95.6" data-decimals="1" data-suffix="%">0</span></b><span>45 题评测，严格执行一致率</span></div>
    <div class="ppf-cell rv"><b><span data-count="2.25" data-decimals="2" data-suffix=" s">0</span></b><span>提问到结论，平均端到端</span></div>
  </div>
</section>

<!-- ⑤ 对话即分析（浅灰幕，CSS 聊天气泡逐条入场） -->
<section class="pch" id="chat">
  <div class="pch-in">
    <h2 class="sec-title dark rv">对话，就是新的<span class="gt">查询语言</span>。</h2>
    <div class="pch-demo rv" id="chatDemo">
      <div class="bubble user" data-seq="1">成交额最高的前五个品类</div>
      <div class="bubble agent" data-seq="2"><i class="b-av">数</i>
        <div><b>数码家电一骑绝尘。</b>第一名是第二名的 4.4 倍；前五合计占总盘 85.9%。</div></div>
      <div class="bubble mini" data-seq="3">SELECT category_l1, SUM(amount) AS gmv FROM v_sales … GROUP BY 1 ORDER BY 2 DESC LIMIT 5</div>
      <div class="bubble bars" data-seq="4"><i style="--h:100%"></i><i style="--h:23%"></i><i style="--h:11%"></i><i style="--h:9%"></i><i style="--h:7%"></i></div>
    </div>
    <p class="pch-note rv">SQL、图表、结论，全部来自真实查询 · 执行轨迹可回看</p>
  </div>
</section>

<!-- ⑥ 技术规格（黑幕，Apple 式规格表） -->
<section class="psp" id="specs">
  <h2 class="sec-title rv">技术规格</h2>
  <div class="psp-in">
    <div class="psp-row rv"><b>架构</b><span>四层：交互 / 智能体 / 语义 / 数据，FastAPI + SSE 流式</span></div>
    <div class="psp-row rv"><b>查询引擎</b><span>DuckDB 列式引擎 · Parquet 存储 · 只读连接</span></div>
    <div class="psp-row rv"><b>大模型</b><span>DeepSeek V3 / R1 · OpenAI 兼容协议 · 四档推理强度</span></div>
    <div class="psp-row rv"><b>前端</b><span>原生 HTML / CSS / JavaScript · ECharts · 零框架</span></div>
    <div class="psp-row rv"><b>安全</b><span>SQL 语法树白名单 · 11 类攻击全拦截 · 行数上限与超时中断</span></div>
    <div class="psp-row rv"><b>可观测</b><span>执行轨迹 · Token 用量与缓存命中率监控</span></div>
    <div class="psp-row rv"><b>部署</b><span>Docker · 腾讯云 CloudBase 云托管 · 自动扩缩容</span></div>
    <div class="psp-row rv"><b>数据</b><span>6 表 2 视图 · 2024 全年 · 固定种子可复现</span></div>
  </div>
</section>

<!-- ⑦ 结尾 CTA -->
<section class="pend">
  <h2 class="pend-title rv">现在，问它一句。</h2>
  <div class="pend-btns rv">
    <a class="pbtn" href="/app">打开数语</a>
    <a class="pbtn ghost" href="/">回到个人站</a>
  </div>
</section>

</main>

<footer class="pfoot">
  <p>数语 · 《大数据导论》结课项目 · 席润钊 李雅晟 · 大数据 2611</p>
  <p class="pfoot-links"><a href="/">个人站</a><a href="/blog">文章</a><a href="/showcase">旧版展示页</a><a href="/usage">Token 监控</a></p>
</footer>

<script src="/static/site/shuyu.js"></script>
</body>
</html>
```

注意：
- 六个 `.tile-art` 里的【内联SVG：…】要替换成**手写的 40×40 线性图标 SVG**（stroke=currentColor，
  圆角线条，Apple 风格极简），语义如注释所述。
- 文案可微调更 Apple 味（短句、句号、克制），但结构、顺序、class、id 不动。
- 页面 lang 内容全部简体中文。

## 2. 交互契约（shuyu-js 实现；html 已保证元素存在）

1. `#pgrBar`：页面滚动进度 `transform: scaleX(0→1)`，rAF 节流。
2. `.pn`：滚动 > 8px 加 `.scrolled`（CSS 加毛玻璃底与底线）。
3. `.rv`：IntersectionObserver（threshold .15，rootMargin "0px 0px -6% 0px"）加 `.in`，
   同批 stagger delay = idx*90ms（inline transitionDelay，动画后清除）。
4. **hero 视差**：`#heroFrame` 初始 `transform: perspective(1400px) rotateX(14deg) scale(.92)`；
   随 hero 滚动进度 p（0→1，= min(1, scrollTop / hero 高度)）插值到 `rotateX(0) scale(1) translateY(0)`，
   opacity .92→1。rAF 节流，离开 hero 后不再计算。
5. **数字滚动**：`[data-count]` 首次进入视口，从 0 缓动到目标（easeOutExpo 1.4s），
   支持 `data-decimals` 与 `data-suffix`；完成后写最终文本。
6. **聊天气泡**：`#chatDemo.in` 后，`.bubble` 按 `data-seq` 每 700ms 依次加 `.show`。
7. 页内 `a[href^="#"]` 平滑滚动；导航链接点击时 offset 减去 52px 顶栏高度。
8. 全部判空、IIFE、'use strict'，老浏览器无 IntersectionObserver 时直接全部 `.in/.show`。

## 3. 设计令牌（shuyu.css 固定深色，不写亮色）

```
--bg:#000; --bg-2:#101013; --surface:rgba(255,255,255,.045); --surface-2:rgba(255,255,255,.075);
--ink:#f5f5f7; --ink-2:#d2d2d7; --muted:#98989d; --faint:#6e6e73;
--line:rgba(255,255,255,.09); --accent:#2997ff; --accent-2:#bf5af2;
--gray-sec:#f5f5f7;  /* 浅灰幕文字色 --dark-on-gray:#1d1d1f; --muted-on-gray:#6e6e73 */
--sans:-apple-system,"SF Pro SC","PingFang SC","Helvetica Neue","Microsoft YaHei",sans-serif;
--ease:cubic-bezier(.25,.1,.25,1);
--grad:linear-gradient(90deg,#2997ff,#bf5af2);
```

## 4. 各段视觉规格（shuyu.css 必须实现）

- **全局**：body 黑底 --ink 字；`::selection` accent；滚动条细暗。
- **.pgr**：fixed 顶部 2px，`i` 用 --grad 渐变 scaleX，transform-origin left。
- **.pn**：fixed 全宽，高 52px，默认透明；`.scrolled` 时 `rgba(0,0,0,.72)+blur(20px) saturate(180%)+底线`。
  内部 flex：brand 左（.pn-mark 22px 渐变圆角块白字）、links 中 12px --muted hover 白、
  .pn-cta 右：胶囊 999 半径，--accent 底白字 12px，hover 变亮。
- **.ph**：min-height 100vh，内容居中，padding-top 120px。
  .ph-kicker 13px --accent 字距 .12em；.ph-title clamp(72px,14vw,160px) weight700 字距 -.04em，
  **渐变字**（白→#86868b，background-clip）；.ph-tag clamp(26px,4.4vw,44px) weight600；
  .ph-sub 17px --muted；.ph-links 两个 .plink（17px --accent，i 箭头 hover 右移 3px；.dim 为 --ink-2）。
  .ph-visual：max-width 1080px 居中 margin-top 56px；.ph-frame 玻璃卡（radius 20px、--surface 底、
  --line 边框、大投影），.ph-chrome 三个灰点 + 地址胶囊；img 圆角下沿、display block 宽 100%。
- **.pst**：浅灰幕 `background:var(--gray-sec); color:var(--dark-on-gray)`，py 130px，
  文案居中 max-width 780px；.pst-line clamp(24px,3.6vw,40px) weight600 行高 1.5，间距 28px；
  .gt 渐变字（蓝→紫，clip）。
- **.pft**：黑幕 py 120px；.sec-title clamp(32px,5vw,56px) weight700 居中（.gt2 渐变字）；
  .tiles grid 3 列 gap 22px max-width 1180px；.tile 玻璃卡 radius 22px padding 34px 28px，
  .tile-art svg 40px --accent；h3 21px weight600 margin 20px 0 8px；p 14px --muted 行高 1.75；
  hover translateY(-6px)+边框亮+发光（同主站玻璃 hover 规格）。
- **.ppf**：黑幕 py 140px 居中；.ppf-grid 2×2（宽屏一行 4 个）gap 18px max-width 1080px；
  .ppf-cell 玻璃卡 radius 22px padding 40px 24px；b clamp(40px,6vw,72px) weight700 **渐变字** mono 数字；
  span 13px --muted。
- **.pch**：浅灰幕；.sec-title.dark 用 --dark-on-gray；.pch-demo max-width 640px 居中，
  玻璃白卡（radius 24px、#fff 底、深投影、padding 28px）内气泡列：
  .bubble 初始 opacity0 translateY(14px)，.show 复位（400ms）；
  .user 右对齐 --accent 底白字 radius 18 18 4 18；.agent 左对齐 #e8e8ed 底深字 radius 18 18 18 4，
  .b-av 18px 黑底白字小方块；.mini mono 11px --muted-on-gray 浅底全圆角（模拟 SQL）；
  .bars 5 根柱（i 高 --h，--accent 渐变，底部对齐，radius 4px，入场后 600ms 从 0 长高）；
  .pch-note 13px --muted-on-gray 居中。
- **.psp**：黑幕 py 120px；.psp-in max-width 760px；.psp-row grid 180px 1fr，padding 20px 0，
  行间 --line 分隔；b 14px --ink；span 14px --muted 行高 1.7。
- **.pend**：黑幕 py 160px 居中；.pend-title clamp(40px,7vw,80px) weight700 渐变字；
  .pbtn 胶囊 --accent 底白字 16px padding 12px 26px，hover 亮；.ghost 透明底 --accent 字边框。
- **.pfoot**：--bg-2 底，12px --faint，py 40px 居中；.pfoot-links a --muted hover 白，间距 18px。
- **响应式**：1100px tiles 2 列；720px tiles 1 列、.ppf-grid 2×2 保持、hero 标题收小、
  .psp-row 单列堆叠（b 上 span 下）。
- 所有过渡 --ease 200-300ms；.rv/.in 动画同主站规格（translateY 28px + scale .985 → 复位 700ms）。

## 5. 归属

| 文件 | 负责人 |
|---|---|
| `shuyu/web/shuyu.html` | shuyu-html agent |
| `shuyu/web/site/shuyu.css` | shuyu-css agent |
| `shuyu/web/site/shuyu.js` | shuyu-js agent |
| `shuyu/app/main.py` 路由、blog.py 入口链接、验证与提交 | lead |

/* ==========================================================================
   席润钊 · 个人站交互脚本（site.js）
   主题切换 / 滚动进度 / 入场揭示（stagger）/ 导航状态 / 平滑锚点 / 页脚年份
   零依赖原生 JS；所有 DOM 查询均判空，任何页面缺元素都不会抛错。
   契约见 docs/SITE_SPEC.md §4 —— blog.py 保证 #theme-btn / #prog / .rv /
   header.nav / [data-nav] / #year 的存在，本脚本只负责行为，不负责兜底结构。
   ========================================================================== */
(() => {
  'use strict';

  /* ---------------- 小工具 ---------------- */
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => Array.from(document.querySelectorAll(s));
  const root = document.documentElement;
  // 尊重系统的「减弱动态效果」偏好：命中时不做延迟与平滑滚动
  const reduceMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  /* ---------------- 1. 主题切换 ----------------
     首帧主题由 <head> 内联脚本写入 html[data-theme]（避免闪白），
     这里只接管按钮：light ⇄ dark，并持久化到 localStorage('site.theme')。
     图标显隐交给 CSS（html[data-theme] .i-sun / .i-moon），不碰 SVG。 */
  const themeBtn = $('#theme-btn');
  if (themeBtn) {
    themeBtn.setAttribute('aria-pressed', String(root.dataset.theme === 'dark'));
    themeBtn.addEventListener('click', () => {
      const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
      root.dataset.theme = next;
      themeBtn.setAttribute('aria-pressed', String(next === 'dark'));
      // Safari 无痕模式下 localStorage 会抛异常，静默降级即可
      try { window.localStorage.setItem('site.theme', next); } catch (e) { /* 忽略 */ }
    });
  }

  /* ---------------- 2. 滚动进度 + 3. 导航吸顶态 ----------------
     共用一个 rAF 节流的绘制回调：#prog 用 scaleX(0→1)（顶部 0、底部 1），
     header.nav 滚过 8px 加 .scrolled，回到顶部移除。 */
  const prog = $('#prog');
  const nav = $('header.nav') || $('.nav');
  let ticking = false;

  function paint() {
    ticking = false;
    const top = window.scrollY || root.scrollTop || 0;
    if (prog) {
      // scrollHeight 含横向溢出时为 0 或异常，max<=0 视为整页无需滚动
      const max = root.scrollHeight - window.innerHeight;
      const p = max > 0 ? Math.min(1, Math.max(0, top / max)) : 0;
      prog.style.transform = 'scaleX(' + p.toFixed(4) + ')';
    }
    if (nav) nav.classList.toggle('scrolled', top > 8);
  }

  function onScroll() {
    if (ticking) return; // 一帧内多次滚动事件只画一次
    ticking = true;
    requestAnimationFrame(paint);
  }

  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onScroll);
  paint(); // 首屏（可能带锚点位置刷新恢复）也要有正确状态

  /* ---------------- 4. 入场揭示 .rv → .in ----------------
     IntersectionObserver 一次性观察：进入视口加 .in 并 unobserve；
     已带 .in 的（如 SSR 兜底）直接跳过观察。
     同一批进入的元素按文档顺序做 60ms 阶梯的 transitionDelay，
     动画结束后清掉内联值，避免污染后续 hover 过渡。 */
  const revealEls = $$('.rv').filter((el) => !el.classList.contains('in'));
  if (revealEls.length) {
    if ('IntersectionObserver' in window) {
      const io = new IntersectionObserver((entries) => {
        const fresh = entries.filter((en) => en.isIntersecting && !en.target.classList.contains('in'));
        if (!fresh.length) return;
        // 回调内顺序不保证，按文档顺序排一次，stagger 才稳定（自上而下）
        fresh.sort((a, b) =>
          (a.target.compareDocumentPosition(b.target) & Node.DOCUMENT_POSITION_FOLLOWING) ? -1 : 1);
        fresh.forEach((en, i) => {
          const el = en.target;
          io.unobserve(el); // 只揭示一次
          const delay = reduceMotion ? 0 : i * 60;
          if (delay > 0) {
            el.style.transitionDelay = delay + 'ms';
            // 过渡约 160–260ms：延迟 + 余量后清理内联值
            setTimeout(() => { el.style.transitionDelay = ''; }, delay + 400);
          }
          el.classList.add('in');
        });
      }, { threshold: 0, rootMargin: '0px 0px -8% 0px' });
      revealEls.forEach((el) => io.observe(el));
    } else {
      // 极老浏览器不支持 IO：直接显示，内容不可见比动画缺失更糟
      revealEls.forEach((el) => el.classList.add('in'));
    }
  }

  /* ---------------- 5. 导航高亮 ----------------
     按 location.pathname 逐段前缀匹配：/blog/xxx 命中 blog，/ 不命中任何项。 */
  const path = location.pathname || '/';
  $$('[data-nav]').forEach((a) => {
    const key = a.dataset.nav;
    if (!key) return;
    const base = '/' + key;
    if (path === base || path.indexOf(base + '/') === 0) a.classList.add('active');
  });

  /* ---------------- 6. 页脚年份 ---------------- */
  const year = $('#year');
  if (year) year.textContent = String(new Date().getFullYear());

  /* ---------------- 7. 页内锚点平滑滚动 ----------------
     只对能解析到目标的 #hash 生效；解析失败 / 目标不存在一律放行默认行为。 */
  $$('a[href^="#"]').forEach((a) => {
    a.addEventListener('click', (e) => {
      const href = a.getAttribute('href') || '';
      if (href.length < 2) return; // 裸 "#" 不拦截，避免页面跳到顶
      let target = null;
      try { target = document.querySelector(href); } catch (err) { return; } // 非法选择器
      if (!target) return;
      e.preventDefault();
      target.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
      // 地址栏同步锚点，replaceState 不新增历史记录
      try { history.replaceState(null, '', href); } catch (err) { /* file:// 下可能抛错 */ }
    });
  });
})();

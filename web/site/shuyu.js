/* 数语产品页交互脚本（SHUYU_PAGE_SPEC §2 交互契约）
 * 零依赖原生 JS · IIFE · 所有 DOM 查询判空
 * 覆盖：滚动进度 / 导航毛玻璃 / .rv 渐显 stagger / hero 视差 /
 *       数字滚动 / 聊天气泡序列 / 锚点平滑滚动 / 老浏览器降级
 */
(function () {
  'use strict';

  /* ────────────────────────────────────────────────
   * ⓪ 通用工具
   * ──────────────────────────────────────────────── */

  var raf = window.requestAnimationFrame || function (cb) {
    return window.setTimeout(function () { cb(Date.now()); }, 16);
  };

  /** 当前滚动距离（兼容旧浏览器） */
  function scrollTop() {
    return window.pageYOffset
      || (document.documentElement && document.documentElement.scrollTop)
      || 0;
  }

  /** 是否偏好减弱动效 */
  function prefersReduced() {
    return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  /** 数值插值 a→b，t∈[0,1] */
  function lerp(a, b, t) { return a + (b - a) * t; }

  /** 限制到 [0,1] */
  function clamp01(v) { return v < 0 ? 0 : v > 1 ? 1 : v; }

  var HAS_IO = 'IntersectionObserver' in window;

  /* ────────────────────────────────────────────────
   * ① 顶部滚动进度条 #pgrBar（scaleX 0→1）
   * ② 导航栏 #pn（滚动 >8px 加 .scrolled）
   * ④ hero 视差 #heroFrame
   * —— 三者共用同一个 rAF 滚动循环，避免多次监听
   * ──────────────────────────────────────────────── */

  var pgrBar = document.getElementById('pgrBar');
  var nav = document.getElementById('pn');
  var heroFrame = document.getElementById('heroFrame');
  var heroSection = heroFrame
    ? (heroFrame.closest('.ph') || document.getElementById('overview'))
    : null;

  /* 视差端点：初始 14deg / .92 / +24px / opacity .92 → 终态 0deg / 1 / 0 / 1 */
  var P_FROM = { rx: 14, sc: 0.92, ty: 24, op: 0.92 };
  var P_TO = { rx: 0, sc: 1, ty: 0, op: 1 };

  var lastProg = -1;        /* 已写入的进度条值，去重 */
  var navScrolled = null;   /* 已写入的导航状态，去重 */
  var lastP = -1;           /* 已写入的视差 p，去重（p 不变时跳过写入） */
  var heroH = 0;            /* hero 高度缓存，resize / load 时刷新 */
  var REDUCED = prefersReduced(); /* 减弱动效：视差直接终态，滚动中不再插值 */

  /** 刷新 hero 高度缓存 */
  function measureHero() {
    if (heroSection && heroSection.offsetHeight) {
      heroH = heroSection.offsetHeight;
    }
  }

  /** 写入 hero 视差样式（p∈[0,1]；终态幂等，p 未变化直接返回） */
  function applyParallax(p) {
    if (!heroFrame || p === lastP) { return; }
    lastP = p;
    heroFrame.style.transform =
      'perspective(1400px) rotateX(' + lerp(P_FROM.rx, P_TO.rx, p).toFixed(3) + 'deg)' +
      ' scale(' + lerp(P_FROM.sc, P_TO.sc, p).toFixed(4) + ')' +
      ' translateY(' + lerp(P_FROM.ty, P_TO.ty, p).toFixed(2) + 'px)';
    heroFrame.style.opacity = lerp(P_FROM.op, P_TO.op, p).toFixed(3);
  }

  /** 单次滚动同步：进度条 + 导航态 + 视差 */
  function syncScroll() {
    var top = scrollTop();

    /* ① 进度条 */
    if (pgrBar) {
      var root = document.documentElement;
      var max = (root.scrollHeight || 0) - window.innerHeight;
      var prog = max > 0 ? clamp01(top / max) : 1;
      prog = Math.round(prog * 1e4) / 1e4;
      if (prog !== lastProg) {
        lastProg = prog;
        pgrBar.style.transform = 'scaleX(' + prog + ')';
      }
    }

    /* ② 导航毛玻璃 */
    if (nav) {
      var sc = top > 8;
      if (sc !== navScrolled) {
        navScrolled = sc;
        nav.classList.toggle('scrolled', sc);
      }
    }

    /* ④ hero 视差：p = min(1, scrollTop / (hero高 × 0.9))；
       p 已到 1 且保持不变时，applyParallax 内部直接跳过，即“出 hero 后停止计算” */
    if (heroFrame && heroH > 0 && !REDUCED) {
      var p = clamp01(top / (heroH * 0.9));
      applyParallax(p);
    }
  }

  var ticking = false;
  function onScroll() {
    if (ticking) { return; }
    ticking = true;
    raf(function () {
      ticking = false;
      syncScroll();
    });
  }

  var resizeTimer = null;
  function onResize() {
    if (resizeTimer) { window.clearTimeout(resizeTimer); }
    resizeTimer = window.setTimeout(function () {
      resizeTimer = null;
      measureHero();
      lastP = -1;   /* 高度变化后允许重算一次视差 */
      lastProg = -1;
      syncScroll();
    }, 150);
  }

  /* ────────────────────────────────────────────────
   * ③ .rv 渐显：IntersectionObserver + 同批文档序 stagger
   *    threshold .15，rootMargin "0px 0px -6% 0px"，
   *    delay = idx × 90ms（inline transitionDelay，动画后清除）
   * ──────────────────────────────────────────────── */

  var rvList = Array.prototype.slice.call(document.querySelectorAll('.rv'));
  var chatDemo = document.getElementById('chatDemo');

  /** 元素加入揭示批次时：加 .in，并按批次内序号 stagger */
  function reveal(el, idxInBatch) {
    if (!el || el.classList.contains('in')) { return; }
    var delay = (idxInBatch || 0) * 90;
    if (delay > 0) { el.style.transitionDelay = delay + 'ms'; }
    el.classList.add('in');
    /* 入场动画约 700ms，动画结束后清除 inline delay，
       避免残留值拖慢 .tile 等元素的 hover 过渡 */
    window.setTimeout(function () {
      if (el.style.transitionDelay) { el.style.transitionDelay = ''; }
    }, 700 + delay);
    /* ⑥ 气泡序列钩子：#chatDemo 揭示后启动逐条入场 */
    if (el === chatDemo) { startBubbles(); }
  }

  function initReveal() {
    if (!HAS_IO || !rvList.length) { return; }
    var io = new IntersectionObserver(function (entries) {
      /* 同批可见元素按文档序排序后再 stagger */
      var batch = entries
        .filter(function (e) { return e.isIntersecting; })
        .map(function (e) { return e.target; })
        .filter(function (el) { return !el.classList.contains('in'); })
        .sort(function (a, b) { return (a.compareDocumentPosition(b) & 4) ? -1 : 1; });
      batch.forEach(function (el, i) { reveal(el, i); io.unobserve(el); });
    }, { threshold: 0.15, rootMargin: '0px 0px -6% 0px' });
    rvList.forEach(function (el) { io.observe(el); });
  }

  /* ────────────────────────────────────────────────
   * ⑤ 数字滚动：[data-count] 首次进入视口，
   *    easeOutExpo 1.4s 从 0 数到目标；
   *    支持 data-decimals / data-suffix（如「160 万行」「95.6%」）
   * ──────────────────────────────────────────────── */

  /** 格式化：整数不带小数点；有 decimals 时 toFixed；再拼接 suffix */
  function fmtCount(v, decimals, suffix) {
    var s = decimals > 0 ? v.toFixed(decimals) : String(Math.round(v));
    return s + (suffix || '');
  }

  /** easeOutExpo：先快后慢，收尾平滑 */
  function easeOutExpo(t) {
    return t >= 1 ? 1 : 1 - Math.pow(2, -10 * t);
  }

  function runCount(el, target, decimals, suffix) {
    var dur = 1400;
    var t0 = null;
    function step(ts) {
      if (t0 === null) { t0 = ts; }
      var t = clamp01((ts - t0) / dur);
      el.textContent = fmtCount(target * easeOutExpo(t), decimals, suffix);
      if (t < 1) { raf(step); } else {
        /* 完成后写入精确终值 */
        el.textContent = fmtCount(target, decimals, suffix);
      }
    }
    raf(step);
  }

  function initCounters() {
    var nodes = Array.prototype.slice.call(document.querySelectorAll('[data-count]'));
    nodes.forEach(function (el) {
      var target = parseFloat(el.getAttribute('data-count'));
      if (isNaN(target)) { return; }
      var decimals = parseInt(el.getAttribute('data-decimals') || '0', 10);
      if (isNaN(decimals) || decimals < 0) { decimals = 0; }
      var suffix = el.getAttribute('data-suffix') || '';
      if (!HAS_IO) { /* 降级：直接终值 */
        el.textContent = fmtCount(target, decimals, suffix);
        return;
      }
      var cio = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (!e.isIntersecting) { return; }
          cio.unobserve(el); /* 只滚一次 */
          runCount(el, target, decimals, suffix);
        });
      }, { threshold: 0.3 });
      cio.observe(el);
    });
  }

  /* ────────────────────────────────────────────────
   * ⑥ 聊天气泡序列：#chatDemo 得 .in 后，
   *    .bubble 按 data-seq 每 700ms 依次加 .show
   * ──────────────────────────────────────────────── */

  var bubblesStarted = false;
  /** immediate=true（无 IO 降级）时跳过序列，同步全部 .show */
  function startBubbles(immediate) {
    if (bubblesStarted || !chatDemo) { return; }
    bubblesStarted = true;
    var bubbles = Array.prototype.slice.call(chatDemo.querySelectorAll('.bubble'));
    bubbles.sort(function (a, b) {
      return (parseFloat(a.getAttribute('data-seq')) || 0)
        - (parseFloat(b.getAttribute('data-seq')) || 0);
    });
    bubbles.forEach(function (b, i) {
      if (immediate) { b.classList.add('show'); }
      else { window.setTimeout(function () { b.classList.add('show'); }, i * 700); }
    });
  }

  /* ────────────────────────────────────────────────
   * ⑦ 页内锚点平滑滚动（顶栏 offset 52px）
   * ──────────────────────────────────────────────── */

  var NAV_OFFSET = 52;

  function initAnchors() {
    document.addEventListener('click', function (ev) {
      if (ev.defaultPrevented || ev.button !== 0) { return; }
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) { return; }
      var link = ev.target && ev.target.closest
        ? ev.target.closest('a[href^="#"]')
        : null;
      if (!link) { return; }
      var hash = link.getAttribute('href') || '';
      if (hash.length < 2) { return; }
      var target = document.getElementById(hash.slice(1));
      if (!target) { return; }
      ev.preventDefault();
      var top = target.getBoundingClientRect().top
        + (window.pageYOffset || document.documentElement.scrollTop || 0)
        - NAV_OFFSET;
      window.scrollTo({ top: top < 0 ? 0 : top, behavior: 'smooth' });
    });
  }

  /* ────────────────────────────────────────────────
   * ⑧ 启动与降级
   * ──────────────────────────────────────────────── */

  /** 无 IntersectionObserver 环境：全部 .rv 直接 .in、气泡直接 .show */
  function fallbackReveal() {
    rvList.forEach(function (el) { el.classList.add('in'); });
    startBubbles(true);
  }

  function init() {
    /* 视差初值：减弱动效直接终态，否则写入 p=0 的初始态 */
    if (heroFrame) {
      measureHero();
      if (REDUCED || heroH <= 0) {
        applyParallax(1);
      } else {
        applyParallax(0);
      }
    }

    if (HAS_IO) {
      initReveal();
    } else {
      fallbackReveal();
    }
    initCounters();  /* 内部含降级：无 IO 时直接写终值 */
    initAnchors();

    /* 滚动统一由单 rAF 循环驱动（进度 / 导航 / 视差） */
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onResize);
    window.addEventListener('load', function () {
      measureHero();
      lastP = -1;
      syncScroll();
    });
    syncScroll(); /* 首帧同步一次，保证初始态正确 */
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();

/* ==========================================================================
   数语 · 炫技页脚本
   滚动进度 / 光标光晕 / 入场揭示 / 数字滚动 / WebGL 网格背景
   ========================================================================== */
(() => {
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => Array.from(document.querySelectorAll(s));

  /* ---------------- 滚动进度 ---------------- */
  const prog = $("#prog");
  function onScroll() {
    const h = document.documentElement.scrollHeight - window.innerHeight;
    const p = h > 0 ? window.scrollY / h : 0;
    if (prog) prog.style.width = (p * 100).toFixed(2) + "%";
    window.__scrollP = p;
  }
  /* 滚到深色幕时导航反色 */
  const nav = $(".nav");
  const darkSecs = [$(".how"), $(".manifesto")].filter(Boolean);
  function syncNav() {
    if (!nav || !darkSecs.length) return;
    const y = window.scrollY + 46;
    const inDark = darkSecs.some((sec) => {
      const top = sec.offsetTop;
      return y >= top && y <= top + sec.offsetHeight;
    });
    nav.classList.toggle("on-dark", inDark);
  }
  window.addEventListener("scroll", () => { onScroll(); syncNav(); }, { passive: true });
  onScroll(); syncNav();

  /* ---------------- 光标光晕 ---------------- */
  const glow = $("#glow");
  let gx = 0, gy = 0, tx = 0, ty = 0;
  document.addEventListener("mousemove", (e) => {
    tx = e.clientX; ty = e.clientY;
    if (glow) glow.style.opacity = "1";
  });
  (function loopGlow() {
    gx += (tx - gx) * 0.12;
    gy += (ty - gy) * 0.12;
    if (glow) glow.style.transform = `translate(${gx}px, ${gy}px) translate(-50%, -50%)`;
    requestAnimationFrame(loopGlow);
  })();

  /* ---------------- Hero 标题碎成粒子 ---------------- */
  (function shatter() {
    const h1 = document.querySelector(".hero h1");
    if (!h1) return;
    // 拆字
    const lines = Array.from(h1.querySelectorAll(".ln > span"));
    let idx = 0;
    lines.forEach((line) => {
      const text = line.textContent;
      line.textContent = "";
      [...text].forEach((ch) => {
        const sp = document.createElement("span");
        sp.className = "hc";
        sp.textContent = ch;
        sp.dataset.i = idx++;
        line.appendChild(sp);
      });
    });
    const chars = Array.from(h1.querySelectorAll(".hc"));
    // 每字一个稳定的爆散方向
    chars.forEach((c, i) => {
      const a = (i * 2.399) % (Math.PI * 2);
      c.dataset.dx = (Math.cos(a) * (60 + (i * 37) % 160)).toFixed(1);
      c.dataset.dy = (Math.sin(a) * (40 + (i * 53) % 120) - 30).toFixed(1);
      c.dataset.rot = (((i * 47) % 50) - 25).toFixed(1);
    });
    function update() {
      const p = Math.min(1, Math.max(0, window.scrollY / (window.innerHeight * 0.85)));
      const k = Math.min(1, p * 1.4);
      chars.forEach((c, i) => {
        const lag = Math.min(1, Math.max(0, k * 1.6 - i * 0.012));
        const e = lag * lag;
        c.style.transform = `translate(${(c.dataset.dx * e).toFixed(1)}px, ${(c.dataset.dy * e).toFixed(1)}px) rotate(${(c.dataset.rot * e).toFixed(1)}deg)`;
        c.style.opacity = (1 - e).toFixed(3);
        c.style.filter = e > 0.2 ? `blur(${(e * 3).toFixed(1)}px)` : "none";
      });
    }
    window.addEventListener("scroll", update, { passive: true });
    update();
  })();

  /* ---------------- 深色幕聚光灯 ---------------- */
  (function spotlight() {
    const secs = [document.querySelector(".how"), document.querySelector(".manifesto")].filter(Boolean);
    secs.forEach((sec) => {
      sec.addEventListener("mousemove", (e) => {
        const r = sec.getBoundingClientRect();
        sec.style.setProperty("--mx", (e.clientX - r.left) + "px");
        sec.style.setProperty("--my", (e.clientY - r.top) + "px");
      });
    });
  })();

  /* ---------------- Hero 视差 ---------------- */
  (function heroParallax() {
    const inner = document.querySelector(".hero-inner");
    const hint = document.querySelector(".scroll-hint");
    if (!inner) return;
    function update() {
      const y = window.scrollY;
      const vh = window.innerHeight;
      if (y > vh * 1.2) return;
      const p = y / vh;
      inner.style.transform = `translateY(${(p * 90).toFixed(1)}px)`;
      inner.style.opacity = (1 - p * 0.85).toFixed(3);
      if (hint) hint.style.opacity = (1 - p * 2.2).toFixed(3);
    }
    window.addEventListener("scroll", update, { passive: true });
    update();
  })();

  /* ---------------- 自定义光标 ---------------- */
  (function cursor() {
    const el = document.getElementById("cursor");
    if (!el || window.matchMedia("(hover: none)").matches) return;
    let x = 0, y = 0, rx = 0, ry = 0;
    document.addEventListener("mousemove", (e) => {
      x = e.clientX; y = e.clientY;
      el.classList.add("on");
    });
    document.querySelectorAll("a, button, .p, .shot-tilt").forEach((t) => {
      t.addEventListener("mouseenter", () => el.classList.add("big"));
      t.addEventListener("mouseleave", () => el.classList.remove("big"));
    });
    (function loop() {
      rx += (x - rx) * 0.2;
      ry += (y - ry) * 0.2;
      el.style.transform = `translate(${rx}px, ${ry}px)`;
      requestAnimationFrame(loop);
    })();
  })();

  /* ---------------- 标题逐字上浮 ---------------- */
  (function rise() {
    document.querySelectorAll(".big").forEach((h) => {
      if (h.dataset.rise) return;
      h.dataset.rise = "1";
      h.classList.add("rise");
      let i = 0;
      const walk = (node) => {
        Array.from(node.childNodes).forEach((n) => {
          if (n.nodeType === 3) {
            const frag = document.createDocumentFragment();
            [...n.textContent].forEach((ch) => {
              const sp = document.createElement("span");
              sp.className = "ch";
              sp.textContent = ch;
              sp.style.transitionDelay = (i++ * 0.022) + "s";
              frag.appendChild(sp);
            });
            node.replaceChild(frag, n);
          } else if (n.nodeType === 1 && n.tagName !== "BR") {
            walk(n);
          }
        });
      };
      walk(h);
    });
    const io3 = new IntersectionObserver((es) => {
      es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io3.unobserve(e.target); } });
    }, { threshold: 0.25 });
    document.querySelectorAll(".big.rise").forEach((h) => io3.observe(h));
  })();

  /* ---------------- 入场揭示 ---------------- */
  const io = new IntersectionObserver((entries) => {
    entries.forEach((en) => {
      if (en.isIntersecting) {
        en.target.classList.add("in");
        io.unobserve(en.target);
      }
    });
  }, { threshold: 0.16, rootMargin: "0px 0px -8% 0px" });
  $$(".rv").forEach((el) => io.observe(el));

  /* ---------------- 数字滚动 ---------------- */
  function fmt(v, mode) {
    if (mode === "wan") return [(v / 1e4).toFixed(1), "万"];
    if (mode === "yi") return [(v / 1e8).toFixed(2), "亿"];
    return [Math.round(v).toString(), ""];
  }
  const cio = new IntersectionObserver((entries) => {
    entries.forEach((en) => {
      if (!en.isIntersecting) return;
      const el = en.target;
      cio.unobserve(el);
      const to = Number(el.dataset.to) || 0;
      const mode = el.dataset.fmt || "";
      const t0 = performance.now();
      const dur = 1500;
      const ease = (x) => 1 - Math.pow(1 - x, 3);
      function tick(now) {
        const k = Math.min(1, (now - t0) / dur);
        const [num, unit] = fmt(to * ease(k), mode);
        el.innerHTML = num + (unit ? `<i>${unit}</i>` : "");
        if (k < 1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    });
  }, { threshold: 0.5 });
  $$(".c b").forEach((el) => cio.observe(el));

  /* ---------------- 跑马灯：跟随滚动速度 ---------------- */
  const track = document.querySelector(".marquee .track");
  let mx2 = 0, lastScroll = window.scrollY, velocity = 0;
  function marquee() {
    if (track) {
      const half = track.scrollWidth / 2;
      mx2 -= 0.55 + Math.min(Math.abs(velocity) * 0.35, 9);
      if (mx2 <= -half) mx2 += half;
      if (mx2 > 0) mx2 -= half;
      track.style.transform = `translateX(${mx2}px)`;
    }
    velocity *= 0.92;
    requestAnimationFrame(marquee);
  }
  window.addEventListener("scroll", () => {
    velocity = window.scrollY - lastScroll;
    lastScroll = window.scrollY;
  }, { passive: true });
  marquee();

  /* ---------------- 机制：纵向滚动 → 横向展开 ---------------- */
  (function hscroll() {
    const how = document.querySelector(".how");
    const track = document.getElementById("hTrack");
    if (!how || !track) return;
    function update() {
      const rect = how.getBoundingClientRect();
      const total = how.offsetHeight - window.innerHeight;
      const p = Math.min(1, Math.max(0, -rect.top / Math.max(1, total)));
      const max = Math.max(0, track.scrollWidth - window.innerWidth + 60);
      track.style.transform = `translateX(${(-p * max).toFixed(1)}px)`;
      window.__howP = p;
    }
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    update();
  })();

  /* ---------------- 终端逐字打印 ---------------- */
  (function term() {
    const el = document.getElementById("termBody");
    if (!el) return;
    const lines = [
      '<span class="q">&gt; 各品类的退款率对比</span>',
      "",
      "SELECT category_l1,",
      "       ROUND(SUM(refund_amt)/SUM(gmv), 4) AS rate",
      "FROM v_orders",
      "WHERE order_date >= '2024-01-01'",
      "GROUP BY 1 ORDER BY 2 DESC;",
      "",
      '<span class="ok">✓ 8 行 · 31 ms · 命中 1 表 2 视图</span>',
    ];
    const plain = lines.map((l) => l.replace(/<[^>]+>/g, ""));
    const full = plain.join("\n");
    let started = false, i = 0;
    function start() {
      if (started) return;
      started = true;
      const timer = setInterval(() => {
        i += 3;
        const txt = full.slice(0, i);
        // 重新套上高亮（按行首尾判断）
        const html = txt.split("\n").map((line) => {
          if (line.startsWith(">")) return `<span class="q">${line}</span>`;
          if (line.startsWith("✓")) return `<span class="ok">${line}</span>`;
          return line;
        }).join("\n");
        el.innerHTML = html + (i < full.length ? '<span class="caret"></span>' : "");
        if (i >= full.length) clearInterval(timer);
      }, 18);
    }
    const io2 = new IntersectionObserver((es) => {
      es.forEach((e) => { if (e.isIntersecting) { start(); io2.disconnect(); } });
    }, { threshold: 0.2 });
    io2.observe(el);
  })();

  /* ---------------- 界面透视：滚动驱动倾角 ---------------- */
  (function tilt() {
    const el = document.getElementById("shotTilt");
    const sec = document.getElementById("shot");
    if (!el || !sec) return;
    function update() {
      const rect = sec.getBoundingClientRect();
      const total = sec.offsetHeight - window.innerHeight;
      const p = Math.min(1, Math.max(0, -rect.top / Math.max(1, total)));
      // 前 55% 完成翻转与放大，之后保持
      const k = Math.min(1, p / 0.55);
      const ease = 1 - Math.pow(1 - k, 3);
      const rx = 17 * (1 - ease);
      const ry = -9 * (1 - ease);
      const sc = 0.72 + 0.33 * ease;
      el.style.transform = `rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) scale(${sc.toFixed(3)})`;
      const head = sec.querySelector(".shot-head");
      if (head) {
        const fade = Math.min(1, Math.max(0, (p - 0.18) / 0.22));
        head.style.opacity = (1 - fade).toFixed(3);
        head.style.transform = `translateY(${(-fade * 26).toFixed(1)}px)`;
      }
    }
    window.addEventListener("scroll", update, { passive: true });
    update();
  })();

  /* ---------------- 评测图表：进入视口时填充 ---------------- */
  (function bars() {
    const card = document.getElementById("chartCard");
    if (!card) return;
    const rows = Array.from(card.querySelectorAll(".bar-row"));
    const bio = new IntersectionObserver((entries) => {
      entries.forEach((en) => {
        if (!en.isIntersecting) return;
        bio.disconnect();
        rows.forEach((row, i) => {
          const v = Number(row.dataset.v) || 0;
          row.classList.toggle("full", v >= 99.9);
          setTimeout(() => {
            row.querySelector(".bt i").style.width = v + "%";
          }, 120 + i * 90);
        });
      });
    }, { threshold: 0.35 });
    bio.observe(card);
  })();

  /* ---------------- 宣言：滚动缩放 ---------------- */
  (function manifesto() {
    const sec = document.getElementById("manifesto");
    const text = document.getElementById("mfText");
    if (!sec || !text) return;
    function update() {
      const r = sec.getBoundingClientRect();
      const vh = window.innerHeight;
      // 0 = 刚进入, 1 = 居中
      const p = Math.min(1, Math.max(0, (vh - r.top) / (vh + r.height)));
      const k = Math.min(1, p * 1.6);
      text.style.transform = `scale(${(0.94 + k * 0.06).toFixed(3)})`;
      text.style.opacity = (0.45 + k * 0.55).toFixed(3);
    }
    window.addEventListener("scroll", update, { passive: true });
    update();
  })();

  /* ---------------- 磁吸按钮 ---------------- */
  (function magnetic() {
    document.querySelectorAll(".btn").forEach((el) => {
      el.addEventListener("mousemove", (e) => {
        const r = el.getBoundingClientRect();
        const dx = (e.clientX - (r.left + r.width / 2)) * 0.22;
        const dy = (e.clientY - (r.top + r.height / 2)) * 0.28;
        el.style.transform = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px)`;
      });
      el.addEventListener("mouseleave", () => {
        el.style.transition = "transform .45s cubic-bezier(.16,1,.3,1)";
        el.style.transform = "none";
        setTimeout(() => (el.style.transition = ""), 460);
      });
    });
  })();

  /* ---------------- 进入应用的转场 ---------------- */
  (function transition() {
    const wipe = document.getElementById("wipe");
    if (!wipe) return;
    document.querySelectorAll('a[href="/"]').forEach((a) => {
      a.addEventListener("click", (e) => {
        e.preventDefault();
        wipe.classList.add("go");
        setTimeout(() => (location.href = "/"), 380);
      });
    });
  })();

  /* ---------------- 对比滑块 ---------------- */
  (function compare() {
    const box = document.getElementById("cmp");
    const handle = document.getElementById("cmpHandle");
    const after = box && box.querySelector(".cmp-layer.after");
    if (!box || !handle || !after) return;
    let dragging = false;
    function set(x) {
      const r = box.getBoundingClientRect();
      const p = Math.min(0.97, Math.max(0.03, (x - r.left) / r.width));
      after.style.clipPath = `inset(0 0 0 ${(p * 100).toFixed(2)}%)`;
      handle.style.left = (p * 100).toFixed(2) + "%";
    }
    box.addEventListener("pointerdown", (e) => { dragging = true; set(e.clientX); e.preventDefault(); });
    window.addEventListener("pointermove", (e) => { if (dragging) set(e.clientX); });
    window.addEventListener("pointerup", () => { dragging = false; });
    window.addEventListener("pointercancel", () => { dragging = false; });
  })();

  /* ---------------- 光标轨迹（带惯性的粒子尾迹） ---------------- */
  (function trail() {
    const cvs = document.getElementById("trail");
    if (!cvs) return;
    const ctx = cvs.getContext("2d");
    let w = 0, h = 0, dpr = 1;
    const pts = [];
    function resize() {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = window.innerWidth; h = window.innerHeight;
      cvs.width = w * dpr; cvs.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    resize();
    window.addEventListener("resize", resize);
    let last = null;
    document.addEventListener("mousemove", (e) => {
      if (last) {
        const dx = e.clientX - last.x, dy = e.clientY - last.y;
        const n = Math.min(6, Math.max(1, Math.round(Math.hypot(dx, dy) / 8)));
        for (let i = 0; i < n; i++) {
          pts.push({
            x: last.x + dx * (i / n), y: last.y + dy * (i / n),
            vx: (Math.random() - .5) * .6, vy: (Math.random() - .5) * .6,
            l: 1, r: 2.0 + Math.random() * 2.2,
            blue: Math.random() < .3,
          });
        }
      }
      last = { x: e.clientX, y: e.clientY };
    });
    (function loop() {
      ctx.clearRect(0, 0, w, h);
      for (let i = pts.length - 1; i >= 0; i--) {
        const p = pts[i];
        p.l -= 0.013; p.x += p.vx; p.y += p.vy; p.vy += 0.04;
        if (p.l <= 0) { pts.splice(i, 1); continue; }
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r * p.l, 0, Math.PI * 2);
        ctx.fillStyle = p.blue
          ? `rgba(26,92,224,${(p.l * .7).toFixed(3)})`
          : `rgba(11,13,16,${(p.l * .5).toFixed(3)})`;
        ctx.fill();
      }
      if (pts.length > 700) pts.splice(0, pts.length - 700);
      requestAnimationFrame(loop);
    })();
  })();

  /* ---------------- 能力轮播：封面流 ---------------- */
  (function carousel() {
    const sec = document.getElementById("car");
    const stage = document.getElementById("carStage");
    if (!sec || !stage) return;
    const cards = Array.from(stage.querySelectorAll(".car-card"));
    const N = cards.length;
    let cur = 0, target = 0;

    function layout(pos) {
      cards.forEach((c, i) => {
        const off = i - pos;
        const abs = Math.abs(off);
        const x = off * 214;
        const z = -abs * 132;
        const ry = -off * 24;
        c.style.transform = `translateX(${x.toFixed(1)}px) translateZ(${z.toFixed(1)}px) rotateY(${ry.toFixed(1)}deg)`;
        c.style.opacity = abs > 2.9 ? 0 : 1;
        c.style.zIndex = String(100 - Math.round(abs * 10));
        c.style.pointerEvents = abs < 0.6 ? "auto" : "none";
      });
    }

    function update() {
      const rect = sec.getBoundingClientRect();
      const vh = window.innerHeight;
      const p = Math.min(1, Math.max(0, (vh - rect.top) / (vh + rect.height)));
      target = p * (N - 1);
    }
    (function loop() {
      cur += (target - cur) * 0.12;
      layout(cur);
      requestAnimationFrame(loop);
    })();
    window.addEventListener("scroll", update, { passive: true });
    update();
    layout(0);
  })();

  /* ---------------- 角标计数 ---------------- */
  (function hud() {
    const num = document.getElementById("hudNum");
    const hudEl = document.getElementById("hud");
    if (!num || !hudEl) return;
    const ids = ["top", "scale", "how", "manifesto", "shot", "compare", "proof"];
    function update() {
      const mid = window.innerHeight * 0.42;
      let idx = 0;
      ids.forEach((id, i) => {
        const el = document.getElementById(id);
        if (el && el.getBoundingClientRect().top <= mid) idx = i;
      });
      num.textContent = String(idx + 1).padStart(2, "0");
      const nearBottom = window.innerHeight + window.scrollY > document.body.scrollHeight - 260;
      hudEl.classList.toggle("hide", nearBottom);
      const cur = document.getElementById(ids[idx]);
      hudEl.classList.toggle("dark", !!cur && (cur.id === "how" || cur.id === "manifesto"));
    }
    window.addEventListener("scroll", update, { passive: true });
    update();
  })();

  /* ---------------- 章节指示点 ---------------- */
  (function dots() {
    const nav = document.getElementById("dots");
    if (!nav) return;
    const links = Array.from(nav.querySelectorAll("a"));
    const secs = ["top", "scale", "how", "manifesto", "shot", "compare", "proof"].map((id) => document.getElementById(id));
    const darkIds = new Set(["how", "manifesto"]);
    function update() {
      const mid = window.innerHeight * 0.42;
      let active = 0;
      secs.forEach((sec, i) => {
        if (!sec) return;
        const r = sec.getBoundingClientRect();
        if (r.top <= mid) active = i;
      });
      links.forEach((a, i) => a.classList.toggle("on", i === active));
      nav.classList.toggle("dark", darkIds.has(secs[active]?.id));
    }
    window.addEventListener("scroll", update, { passive: true });
    update();
  })();

  /* ---------------- WebGL 背景 ---------------- */
  const canvas = $("#bg");
  if (!canvas || !window.THREE) return;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0xFBF9F5, 16, 46);

  const camera = new THREE.PerspectiveCamera(44, 1, 0.1, 120);
  camera.position.set(0, 3.4, 10);
  camera.lookAt(0, 1.1, 0);

  /* 地平网格：细线，向远处收敛 */
  const gridGeo = new THREE.BufferGeometry();
  const pts = [];
  const S = 46, STEP = 2.3, FAR = 74;
  for (let x = -S; x <= S; x += STEP) { pts.push(x, 0, -FAR, x, 0, S); }
  for (let z = -FAR; z <= S; z += STEP) { pts.push(-S, 0, z, S, 0, z); }
  gridGeo.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
  const grid = new THREE.LineSegments(
    gridGeo,
    new THREE.LineBasicMaterial({ color: 0xD9DEE8, transparent: true, opacity: 0.85 })
  );
  scene.add(grid);

  /* 粒子：稀疏的蓝色数据点 */
  const N = 900;
  const pGeo = new THREE.BufferGeometry();
  const pos = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) {
    pos[i * 3] = (Math.random() - 0.5) * 70;
    pos[i * 3 + 1] = Math.random() * 14 + 0.2;
    pos[i * 3 + 2] = (Math.random() - 0.5) * 90 - 10;
  }
  pGeo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  const points = new THREE.Points(pGeo, new THREE.PointsMaterial({
    color: 0x1A5CE0, size: 0.055, transparent: true, opacity: 0.55,
    sizeAttenuation: true,
  }));
  scene.add(points);

  /* 悬浮的线框多面体：整页的视觉锚点 */
  const ico = new THREE.Group();
  const icoGeo = new THREE.IcosahedronGeometry(2.05, 1);
  const icoWire = new THREE.LineSegments(
    new THREE.WireframeGeometry(icoGeo),
    new THREE.LineBasicMaterial({ color: 0x1A5CE0, transparent: true, opacity: 0.5 })
  );
  ico.add(icoWire);
  const icoInner = new THREE.Mesh(
    new THREE.IcosahedronGeometry(1.28, 0),
    new THREE.MeshBasicMaterial({ color: 0x2C6BF0, transparent: true, opacity: 0.1, wireframe: true })
  );
  ico.add(icoInner);
  const halo = new THREE.Mesh(
    new THREE.RingGeometry(2.9, 2.92, 96),
    new THREE.MeshBasicMaterial({ color: 0x1A5CE0, transparent: true, opacity: 0.14, side: THREE.DoubleSide })
  );
  halo.rotation.x = Math.PI / 2.1;
  ico.add(halo);
  ico.position.set(4.4, 2.6, -3.2);
  scene.add(ico);

  /* 一条高亮的“数据脊线” */
  const spinePts = [];
  for (let z = 0; z >= -60; z -= 1) {
    spinePts.push(new THREE.Vector3(Math.sin(z * 0.12) * 3.4, 1.2 + Math.cos(z * 0.08) * 1.4, z));
  }
  const spine = new THREE.Line(
    new THREE.BufferGeometry().setFromPoints(spinePts),
    new THREE.LineBasicMaterial({ color: 0x1A5CE0, transparent: true, opacity: 0.5 })
  );
  scene.add(spine);

  let mx = 0, my = 0, tmx = 0, tmy = 0;
  document.addEventListener("mousemove", (e) => {
    tmx = (e.clientX / window.innerWidth - 0.5) * 2;
    tmy = (e.clientY / window.innerHeight - 0.5) * 2;
  });

  function resize() {
    const w = window.innerWidth;
    const h = canvas.clientHeight || window.innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  window.addEventListener("resize", resize);
  resize();

  const clock = new THREE.Clock();
  function frame() {
    requestAnimationFrame(frame);
    if (document.hidden) return;
    const t = clock.getElapsedTime();
    const sp = window.__scrollP || 0;
    mx += (tmx - mx) * 0.05;
    my += (tmy - my) * 0.05;

    // 滚动推进：镜头前移 + 轻微下压
    camera.position.z = 10 - sp * 3.4;
    camera.position.x = mx * 1.6;
    camera.position.y = 3.4 + my * 0.5 + sp * 1.2;
    camera.lookAt(mx * 0.8, 1.1 + sp * 0.6, -6);

    grid.position.z = (t * 0.35) % STEP;
    points.rotation.y = t * 0.012;
    spine.rotation.y = mx * 0.06;

    ico.rotation.y = t * 0.18 + mx * 0.35;
    ico.rotation.x = Math.sin(t * 0.22) * 0.18 + my * 0.12;
    ico.position.y = 2.6 + Math.sin(t * 0.5) * 0.12 + sp * 2.2;
    halo.rotation.z = t * 0.12;

    renderer.render(scene, camera);
  }
  frame();
})();

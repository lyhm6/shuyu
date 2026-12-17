/* ==========================================================================
   数语 ShuYu · 前端交互
   ========================================================================== */
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

const state = {
  sessionId: "sess-" + Math.random().toString(36).slice(2, 10),
  busy: false,
  chart: null,
  result: null,
  sql: "",
  steps: [],
  meta: { tables: [], examples: [], usage: null, totalMs: 0 },
  agentBubble: null,
  agentBuffer: "",
  datasetId: "shuyu",
  suggestions: [],
  offline: false,
  lastQuestion: "",
  lastTitle: "",
  lastExplain: "",
  tableRows: [],
  tableShown: 0,
  drill: null,
  model: localStorage.getItem("shuyu.model") || "",
  models: [],
  efforts: [],
  datasets: [],
  effort: localStorage.getItem("shuyu.effort") || "standard",
};

const COLUMN_CN = {
  gmv: "成交额（元）", amount: "金额（元）", orders: "订单数", order_cnt: "订单数",
  paid_orders: "有效订单数", cnt: "数量", count: "数量", buyers: "买家数",
  users: "用户数", uv: "独立访客", pv: "浏览量", new_uv: "新访客",
  aov: "客单价（元）", arpu: "人均消费（元）", avg_amount: "平均金额（元）",
  ratio_pct: "占比（%）", pct: "占比（%）", refund_rate_pct: "退款率（%）",
  gross_margin_pct: "毛利率（%）", mom_pct: "环比（%）", cvr_pct: "转化率（%）",
  ym: "月份", month: "月份", hour: "小时", weekday: "星期", channel: "渠道",
  category_l1: "一级品类", category_l2: "二级品类", brand: "品牌", province: "省份",
  city: "城市", member_level: "会员等级", age_group: "年龄段", gender: "性别",
  user_type: "用户类型", day_type: "日期类型", campaign: "活动", reason: "原因",
  product_name: "商品", quantity: "件数", units: "销量", budget: "预算（元）",
  gmv_increment: "增量 GMV（元）", refund_amount: "退款金额（元）",
  conversion_rate: "转化率", stat_date: "日期", order_date: "日期",
  refund_rate_pct: "退款率（%）", cvr_pct: "转化率（%）", mom_pct: "环比（%）",
  ratio_pct: "占比（%）", rep_gmv: "复购成交额（元）", total_gmv: "总成交额（元）",
  one_time_buyer_pct: "一次性买家占比（%）", prev_gmv: "上月成交额（元）",
  gross_margin_pct: "毛利率（%）", orders_count: "订单数",
};

/* ------------------------------------------------------------------ 工具 */
function fmt(v) {
  if (v === null || v === undefined) return "—";
  if (typeof v === "number") {
    const a = Math.abs(v);
    if (a >= 1e8) return (v / 1e8).toFixed(2) + " 亿";
    if (a >= 1e4) return (v / 1e4).toFixed(1) + " 万";
    if (Number.isInteger(v)) return v.toLocaleString("zh-CN");
    return v.toFixed(2);
  }
  return String(v);
}
function fmtCell(v) {
  if (v === null || v === undefined) return "—";
  if (typeof v === "number") {
    if (Number.isInteger(v)) return v.toLocaleString("zh-CN");
    return Math.abs(v) >= 1000 ? v.toLocaleString("zh-CN", { maximumFractionDigits: 2 })
                               : v.toFixed(2);
  }
  return String(v);
}
function cn(col) { return COLUMN_CN[col] || col; }
function esc(s) {
  return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(t._timer);
  t._timer = setTimeout(() => t.classList.remove("show"), 1800);
}
function scrollChat() {
  const c = $("#chat");
  c.scrollTop = c.scrollHeight;
}

/* ------------------------------------------------------------- 初始化 */
async function boot() {
  try {
    const [ds, ov, sug] = await Promise.all([
      fetch("/api/datasets").then((r) => r.json()),
      fetch("/api/overview").then((r) => r.json()),
      fetch("/api/suggestions").then((r) => r.json()),
    ]);
    state.datasetId = ds.active;
    state.datasets = ds.items || [];
    state.suggestions = sug.items || [];
    hideOffline();
    loadModels();
    loadEfforts();
    renderDatasets(ds.items, ds.active);
    if ($("#model-tag")) $("#model-tag").textContent = ov.model || "llm";
    renderStats(ov.overview, ov.column_count);
    renderExamples(state.suggestions);
    renderEmptySamples(state.suggestions);
    renderFavs();
    // 分享链接：?q=问题
    const shared = new URLSearchParams(location.search).get("q");
    if (shared && shared.trim()) {
      setTimeout(() => {
        $("#input").value = shared.trim();
        send();
      }, 260);
    }
  } catch (e) {
    console.error(e);
    $("#hint-status").textContent = "服务未连接";
    showOffline("接口请求失败，可能是后端进程已退出。");
  }
}

/* ------------------------------------------------------------- 离线提示 */
function showOffline(detail) {
  state.offline = true;
  const el = $("#offline");
  if (!el) return;
  if (detail) $("#offline-detail").textContent = detail;
  el.classList.add("show");
}
function hideOffline() {
  state.offline = false;
  $("#offline")?.classList.remove("show");
}

/* 心跳：每隔 15 秒探一次后端，进程挂了立刻提示，而不是等用户提问才报错 */
async function heartbeat() {
  if (document.hidden) return;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 3000);
  try {
    const r = await fetch("/api/health", { cache: "no-store", signal: ctrl.signal });
    clearTimeout(timer);
    if (r.ok) {
      if (state.offline) { hideOffline(); await boot(); toast("已重新连接"); }
    } else {
      showOffline("后端返回异常状态，请查看 logs/server.log。");
    }
  } catch (e) {
    clearTimeout(timer);
    showOffline("后端进程已退出。在项目目录运行 bash scripts/serve.sh 即可恢复。");
  }
}

function fmtShort(n) {
  const a = Math.abs(n);
  if (a >= 1e8) return [n / 1e8, "亿", 2];
  if (a >= 1e4) return [n / 1e4, "万", 1];
  return [n, "", 0];
}

/* 数字翻牌：每一位是一列 0-9，滚到目标数字停住 */
function odometer(el, target) {
  if (typeof target !== "number" || !isFinite(target)) {
    el.textContent = "—";
    return;
  }
  const [num, unit, dp] = fmtShort(target);
  const str = num.toFixed(dp);
  el.innerHTML = "";
  el.classList.add("odo");
  let digitIndex = 0;
  [...str].forEach((ch) => {
    if (/\d/.test(ch)) {
      const col = document.createElement("span");
      col.className = "od-col";
      const strip = document.createElement("span");
      strip.className = "od-strip";
      strip.innerHTML = "0123456789".split("").map((d) => `<i>${d}</i>`).join("");
      strip.style.transitionDelay = (0.12 + digitIndex * 0.06) + "s";
      col.appendChild(strip);
      el.appendChild(col);
      requestAnimationFrame(() => {
        strip.style.transform = `translateY(-${Number(ch)}em)`;
      });
      digitIndex++;
    } else {
      const sp = document.createElement("span");
      sp.className = "od-sep";
      sp.textContent = ch;
      el.appendChild(sp);
    }
  });
  if (unit) {
    const u = document.createElement("small");
    u.textContent = unit;
    el.appendChild(u);
  }
}

/* 数据概览：四个并排指标（不是卡片） */
function renderStats(o, cols) {
  if (!o) return;
  const isShop = o.gmv !== null && o.gmv !== undefined;
  $("#row-count").textContent = fmt(o.total_rows);
  $("#pill-range").textContent = isShop ? "2024 全年" : "已导入";

  const items = isShop
    ? [fmt(o.gmv), fmt(o.paid_orders), fmt(o.buyers), fmt(o.total_rows)]
    : [fmt(o.total_rows), String(o.tables || 0), String(cols || 0),
       fmt(o.tables ? Math.round(o.total_rows / o.tables) : 0)];
  const labels = isShop
    ? ["成交额", "有效订单", "购买用户", "数据行数"]
    : ["数据行数", "数据表", "字段数", "平均每表行数"];

  const raws = isShop
    ? [o.gmv, o.paid_orders, o.buyers, o.total_rows]
    : [o.total_rows, o.tables || 0, cols || 0,
       o.tables ? Math.round(o.total_rows / o.tables) : 0];

  $$(".stats .stat").forEach((el, i) => {
    if (i >= items.length) return;
    el.querySelector(".k").textContent = labels[i];
    const nEl = el.querySelector(".n");
    if (typeof raws[i] === "number") {
      odometer(nEl, raws[i]);
    } else {
      nEl.innerHTML = String(items[i]).replace(/([亿万])/, "<small>$1</small>");
    }
  });
}

/* 示例问题：编号列表行，而不是一排胶囊 */
function renderExamples(items) {
  const box = $("#suggest-chips");
  if (!box) return;
  box.innerHTML = "";
  items.slice(0, 6).forEach((q, i) => {
    box.appendChild(exampleRow(q, i));
  });
}

function exampleRow(q, i, cls) {
  const el = document.createElement("div");
  el.className = cls || "ex-row";
  el.innerHTML = `<span class="idx">${String(i + 1).padStart(2, "0")}</span>
                  <span class="q">${esc(q)}</span>
                  <span class="go">↗</span>`;
  el.onclick = () => { if (!state.busy) { $("#input").value = q; send(); } };
  return el;
}

function renderEmptySamples(items) {
  const box = $("#empty-samples");
  if (!box) return;
  box.innerHTML = "";
  (items || []).slice(0, 3).forEach((q, i) => box.appendChild(exampleRow(q, i, "empty-row")));
}

function renderDatasets(items, active) {
  const cur = items.find((x) => x.id === active) || items[0];
  if (cur) {
    $("#ds-name").textContent = cur.name;
    $("#row-count").textContent = fmt(cur.rows);
  }
  const list = $("#ds-list");
  list.innerHTML = "";
  items.forEach((d) => {
    const el = document.createElement("div");
    el.className = "ds-item" + (d.id === active ? " active" : "");
    el.innerHTML = `
      <div class="ic">${(d.name || "?").slice(0, 1)}</div>
      <div>
        <div class="nm">${esc(d.name)}</div>
        <div class="mt">${fmt(d.rows)} 行 · ${d.tables} 张表</div>
      </div>
      ${d.id === active ? '<div class="tick">✓</div>' : ""}`;
    el.onclick = () => switchDataset(d.id);
    list.appendChild(el);
  });
}

async function switchDataset(id) {
  toggleDsPop(false);
  if (state.busy || id === state.datasetId) return;
  try {
    const r = await fetch("/api/datasets/activate", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id }),
    });
    if (!r.ok) throw new Error("切换失败");
    const ds = await fetch("/api/datasets").then((x) => x.json());
    state.datasetId = ds.active;
    state.datasets = ds.items || [];
    state.sessionId = "sess-" + Math.random().toString(36).slice(2, 10);
    renderDatasets(ds.items, ds.active);
    await refreshAll();
    const cur = ds.items.find((x) => x.id === ds.active);
    toast("已切换到「" + (cur ? cur.name : id) + "」");
  } catch (e) {
    toast("切换数据源失败：" + e.message);
  }
}

async function refreshAll() {
  $("#chat").innerHTML = "";
  const welcome = document.createElement("div");
  welcome.className = "welcome";
  welcome.id = "welcome";
  welcome.innerHTML = `
    <h1>用一句话，问出数据里的答案</h1>
    <p class="sub">不用写 SQL。直接问「上个月哪个品类卖得最好」，我会生成查询、跑出结果、画出图表，并告诉你为什么。</p>
    <div class="stats">
      <div class="stat"><div class="n">—</div><div class="k">成交额</div></div>
      <div class="stat"><div class="n">—</div><div class="k">有效订单</div></div>
      <div class="stat"><div class="n">—</div><div class="k">购买用户</div></div>
      <div class="stat"><div class="n">—</div><div class="k">数据行数</div></div>
    </div>
    <div class="examples">
      <div class="examples-head">试试这样问</div>
      <div id="suggest-chips"></div>
    </div>`;
  $("#chat").appendChild(welcome);
  splitHeadline();
  const [ov, sug] = await Promise.all([
    fetch("/api/overview").then((r) => r.json()),
    fetch("/api/suggestions").then((r) => r.json()),
  ]);
  state.suggestions = sug.items || [];
  renderStats(ov.overview, ov.column_count);
  renderExamples(state.suggestions);
  renderEmptySamples(state.suggestions);
  resetWorkspace();
}

async function uploadFile(file) {
  if (!file) return;
  const btn = $("#btn-upload");
  const old = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = "正在剖析字段…";
  try {
    const buf = await file.arrayBuffer();
    const r = await fetch(`/api/datasets/upload?filename=${encodeURIComponent(file.name)}`, {
      method: "POST", body: buf,
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.error || "导入失败");
    toast(`已导入「${data.dataset.name}」${fmt(data.dataset.rows)} 行`);
    toggleDsPop(false);
    state.sessionId = "sess-" + Math.random().toString(36).slice(2, 10);
    const ds = await fetch("/api/datasets").then((x) => x.json());
    state.datasetId = ds.active;
    state.datasets = ds.items || [];
    renderDatasets(ds.items, ds.active);
    await refreshAll();
  } catch (e) {
    toast("导入失败：" + e.message);
  } finally {
    btn.disabled = false;
    btn.innerHTML = old;
  }
}

function toggleDsPop(show) {
  const pop = $("#ds-pop");
  const next = show === undefined ? !pop.classList.contains("show") : show;
  pop.classList.toggle("show", next);
}

/* ------------------------------------------------------------- 消息渲染 */
function addUserMsg(text) {
  const el = document.createElement("div");
  el.className = "msg user";
  el.innerHTML = `<button class="star-btn${isFav(text) ? " on" : ""}" title="收藏这个问题">★</button>
    <div class="bubble">${esc(text)}</div>`;
  const star = el.querySelector(".star-btn");
  star.onclick = (e) => {
    e.stopPropagation();
    toggleFav(text);
    star.classList.toggle("on", isFav(text));
  };
  $("#chat").appendChild(el);
  scrollChat();
}

/* ---------- 收藏 ---------- */
function readFavs() {
  try { return JSON.parse(localStorage.getItem("shuyu.favs") || "[]"); } catch (e) { return []; }
}
function isFav(q) { return readFavs().some((x) => x.q === q); }
function toggleFav(q) {
  const list = readFavs();
  const i = list.findIndex((x) => x.q === q);
  if (i >= 0) list.splice(i, 1);
  else list.unshift({ q, t: Date.now() });
  localStorage.setItem("shuyu.favs", JSON.stringify(list.slice(0, 12)));
  renderFavs();
}
function renderFavs() {
  const block = $("#fav-block");
  const list = $("#fav-list");
  if (!block || !list) return;
  const items = readFavs();
  if (!items.length) { block.style.display = "none"; return; }
  block.style.display = "block";
  list.innerHTML = items.slice(0, 4).map((it) =>
    `<button class="fav-item" data-q="${esc(it.q)}"><i>★</i><span>${esc(it.q)}</span></button>`).join("");
  list.querySelectorAll(".fav-item").forEach((b) => {
    b.onclick = () => { $("#input").value = b.dataset.q; send(); };
  });
}

function addAgentMsg() {
  const el = document.createElement("div");
  el.className = "msg agent";
  el.innerHTML = `
    <div class="head"><div class="avatar">数</div><div class="who">数语 · 数据分析智能体</div></div>
    <div class="bubble"><div class="insight"><span class="thinking"><i></i><i></i><i></i></span></div></div>`;
  $("#chat").appendChild(el);
  scrollChat();
  return el;
}

function renderInsight(bubble, text, streaming) {
  const target = bubble.querySelector(".insight") || bubble;
  const html = text.split("\n").map((line) => {
    const t = esc(line).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    if (!t.trim()) return "";
    if (/^[•·]\s?/.test(line)) return `<span class="line">${t}</span>`;
    if (/^#{2,3}\s/.test(line)) return `<span class="line" style="font-weight:650;margin-top:6px">${t.replace(/^#+\s*/, "")}</span>`;
    return `<span class="line">${t}</span>`;
  }).join("");
  target.innerHTML = html + (streaming ? '<span class="stream-caret"></span>' : "");
  scrollChat();
}

function addFollowups(bubble, items) {
  const box = document.createElement("div");
  box.className = "followups";
  items.forEach((q) => {
    const b = document.createElement("button");
    b.className = "fu";
    b.textContent = q;
    b.onclick = () => { if (!state.busy) { $("#input").value = q; send(); } };
    box.appendChild(b);
  });
  bubble.appendChild(box);
}

/* ------------------------------------------------------------- 主流程 */
async function send() {
  const input = $("#input");
  const question = input.value.trim();
  if (!question || state.busy) return;

  state.busy = true;
  state.agentBuffer = "";
  state.result = null;
  state.sql = "";
  state.steps = [];
  state.meta = { tables: [], examples: [], usage: null, totalMs: 0 };
  $("#welcome")?.remove();
  $("#btn-send").disabled = true;
  input.value = "";
  input.style.height = "auto";

  state.lastQuestion = question;
  pushHistory(question);
  try {
    const u = new URL(location.href);
    u.searchParams.set("q", question);
    history.replaceState(null, "", u);
  } catch (e) { /* 忽略 */ }
  addUserMsg(question);
  const agentEl = addAgentMsg();
  state.agentBubble = agentEl.querySelector(".bubble");

  resetWorkspace();
  stream.start();
  showRunning("正在理解问题…");

  try {
    const resp = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: state.sessionId, question,
                             dataset: state.datasetId, model: state.model,
                             effort: state.effort }),
    });
    if (!resp.ok || !resp.body) throw new Error("请求失败 " + resp.status);

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buf.indexOf("\n\n")) >= 0) {
        const raw = buf.slice(0, idx);
        buf = buf.slice(idx + 2);
        for (const line of raw.split("\n")) {
          if (!line.startsWith("data: ")) continue;
          try { handleEvent(JSON.parse(line.slice(6))); } catch (e) { console.warn(e, line); }
        }
      }
    }
  } catch (e) {
    const msg = String(e && e.message ? e.message : e);
    const offline = /fetch|Failed|network|Load failed/i.test(msg);
    const html = `
      <div class="err-card">
        <b>${offline ? "连接中断" : "这次没跑通"}</b>
        <span>${offline
          ? "浏览器没能连上本地服务，确认服务在运行后重试。"
          : "处理时出了点问题，可以直接重试，或换个说法再问一次。"}</span>
        <div class="err-actions">
          <button class="err-retry">重试</button>
          <button class="err-copy">复制问题</button>
        </div>
      </div>`;
    const box = state.agentBubble && state.agentBubble.querySelector(".insight");
    if (box) {
      box.innerHTML = html;
      box.querySelector(".err-retry").onclick = () => { $("#input").value = question; send(); };
      box.querySelector(".err-copy").onclick = () => {
        navigator.clipboard?.writeText(question);
        toast("问题已复制");
      };
    }
    if (offline) showOffline("提问时无法连接后端服务，请确认服务仍在运行。");
    hideRunning();
    $("#stage-rail")?.classList.remove("show");
    $("#chart-empty")?.classList.remove("analyzing");
  } finally {
    state.busy = false;
    $("#btn-send").disabled = false;
    hideRunning();
    if (state.agentBubble) {
      const th = state.agentBubble.querySelector(".insight .thinking");
      if (th) th.remove();
    }
  }
}

function handleEvent(ev) {
  switch (ev.type) {
    case "intent":
      break;
    case "stage":
      upsertStep(ev);
      if (ev.status === "running") showRunning(ev.name + "…");
      else if (ev.status === "done") showRunning("正在" + nextStageName(ev.name) + "…");
      break;
    case "rewrite":
      state.meta.rewritten = ev.text;
      break;
    case "schema":
      state.meta.tables = ev.tables || [];
      state.meta.examples = ev.examples || [];
      break;
    case "sql":
      state.sql = ev.sql;
      state.lastTitle = ev.title || "";
      state.lastExplain = ev.explain || "";
      $("#btn-copy-sql").disabled = false;
      renderSql(ev.sql);
      $("#ws-title").textContent = ev.title || "分析结果";
      $("#ws-sub").textContent = ev.explain || "";
      break;
    case "result":
      state.result = ev;
      state.tableRows = ev.rows || [];
      renderTable(ev);
      $("#btn-csv").disabled = false;
      $("#btn-report").disabled = false;
      break;
    case "visual":
      renderVisual(ev.visual);
      $("#result-dot").hidden = !mobileLayout.matches || $(".app").classList.contains("show-results");
      $("#btn-png").disabled = !(ev.visual && ev.visual.option);
      showRunning("正在撰写洞察…");
      break;
    case "insight_delta":
      state.agentBuffer += ev.text;
      renderInsight(state.agentBubble, state.agentBuffer, true);
      break;
    case "markdown":
      renderInsight(state.agentBubble, ev.text, false);
      break;
    case "followups":
      addFollowups(state.agentBubble, ev.items || []);
      scrollChat();
      break;
    case "error":
      state.agentBuffer += (state.agentBuffer ? "\n" : "") + "⚠️ " + ev.message;
      renderInsight(state.agentBubble, state.agentBuffer, false);
      break;
    case "done":
      stream.stop();
      state.meta.usage = ev.usage || null;
      state.meta.totalMs = ev.total_ms || 0;
      renderTraceMeta();
      loadUsage();   // 刷新 Token 用量监控
      if (state.agentBubble) {
        renderInsight(state.agentBubble, state.agentBuffer, false);
      }
      break;
  }
}

function nextStageName(name) {
  const map = { "理解问题": "生成 SQL", "生成 SQL": "执行查询", "撰写洞察": "收尾" };
  return map[name] || name;
}

function showRunning(text) {
  $("#running").classList.add("show");
  $("#running-text").textContent = text;
}
function hideRunning() { $("#running").classList.remove("show"); }

/* ------------------------------------------------------------- 工作区 */
const mobileLayout = matchMedia("(max-width: 1100px)");
function selectView(view) {
  $(".app").classList.toggle("show-results", view === "results");
  $$(".mobile-nav button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.view === view)));
  if (view === "results") {
    $("#result-dot").hidden = true;
    requestAnimationFrame(() => state.chart?.resize());
  }
}
$$(".mobile-nav button").forEach(b => b.onclick = () => selectView(b.dataset.view));
mobileLayout.addEventListener("change", () => selectView("chat"));
document.querySelector("header").addEventListener("click", e => {
  const trigger = e.target.closest("#pill-dataset,#pill-model,#btn-history,#btn-usage");
  if (!trigger) return;
  $$(".ds-pop.show,.hist-pop.show").forEach(pop => {
    if (!trigger.parentElement.contains(pop)) pop.classList.remove("show");
  });
}, true);
function resetWorkspace() {
  $("#result-dot").hidden = true;
  state.chart?.dispose();
  state.chart = null;
  $("#chart-wrap").style.display = "none";
  $("#kpi-grid").style.display = "none";
  $("#kpi-grid").innerHTML = "";
  $("#chart-meta").style.display = "none";
  $("#table-box").innerHTML = "";
  $("#table-tools").innerHTML = "";
  $("#sql-box").innerHTML = '<span class="str">-- 正在生成 SQL…</span>';
  $("#trace").innerHTML = "";
  $("#trace-meta").innerHTML = "";
  $("#chart-empty")?.classList.add("analyzing");
  $("#stage-rail")?.classList.add("show");
  $$("#stage-rail .sr-item").forEach((el) => el.classList.remove("active", "done"));
  ["#ws-title", "#ws-sub", "#chart-meta"].forEach((sel) => {
    const el = $(sel);
    if (el) { el.style.animation = "none"; void el.offsetWidth; el.style.animation = ""; }
  });
  $("#ws-title").textContent = "分析进行中…";
  $("#ws-sub").textContent = "";
  $("#btn-copy-sql").disabled = true;
  $("#btn-csv").disabled = true;
  $("#btn-png").disabled = true;
  $("#btn-report").disabled = true;
  switchTab("pane-chart");
}

function switchTab(id) {
  $$(".tab").forEach((t) => t.classList.toggle("active", t.dataset.pane === id));
  $$(".pane").forEach((p) => p.classList.toggle("active", p.id === id));
  if (id === "pane-chart") setTimeout(() => state.chart?.resize(), 30);
}

function upsertStep(ev) {
  let step = state.steps.find((s) => s.name === ev.name);
  if (!step) {
    step = { name: ev.name, status: ev.status, detail: ev.detail || "", ms: ev.ms };
    state.steps.push(step);
  } else {
    step.status = ev.status;
    if (ev.detail) step.detail = ev.detail;
    if (ev.ms !== undefined) step.ms = ev.ms;
  }
  renderTrace();
  syncStageRail();
}

const STAGE_MAP = { "理解问题": 0, "生成 SQL": 1, "执行查询": 2, "执行": 2, "自检复核": 3, "撰写洞察": 3 };
function syncStageRail() {
  const rail = $("#stage-rail");
  if (!rail || !rail.classList.contains("show")) return;
  const items = Array.from(rail.querySelectorAll(".sr-item"));
  let idx = -1;
  state.steps.forEach((s) => {
    if (s.status === "done" || s.status === "active") idx = Math.max(idx, STAGE_MAP[s.name] ?? -1);
  });
  items.forEach((el, i) => {
    el.classList.toggle("done", i < idx);
    el.classList.toggle("active", i === idx);
  });
}

function renderTrace() {
  const box = $("#trace");
  box.innerHTML = state.steps.map((s, i) => `
    <div class="step ${s.status}">
      <div class="bullet">${s.status === "done" ? "✓" : s.status === "error" ? "!" : i + 1}</div>
      <div>
        <div class="t">${esc(s.name)}</div>
        ${s.detail ? `<div class="d">${esc(s.detail)}</div>` : ""}
      </div>
      <div class="ms">${s.ms !== undefined && s.status === "done" ? s.ms + " ms" : ""}</div>
    </div>`).join("");
}

function renderTraceMeta() {
  const m = state.meta;
  const u = m.usage || {};
  $("#trace-meta").innerHTML = `
    <div class="meta-block">
      <h4>检索增强信息</h4>
      <div class="kv"><span>命中数据表</span><span>${m.tables.map((t) => `<code>${esc(t)}</code>`).join(" ") || "—"}</span></div>
      <div class="kv"><span>相似示例</span><span>${m.examples.map(esc).join("；") || "—"}</span></div>
      ${m.rewritten ? `<div class="kv"><span>改写后问题</span><span>${esc(m.rewritten)}</span></div>` : ""}
    </div>
    <div class="meta-block">
      <h4>运行开销</h4>
      <div class="kv"><span>端到端耗时</span><span>${m.totalMs} ms</span></div>
      <div class="kv"><span>模型调用</span><span>${u.calls || 0} 次</span></div>
      <div class="kv"><span>Token 消耗</span><span>${u.total_tokens || 0}（输入 ${u.prompt_tokens || 0} / 输出 ${u.completion_tokens || 0}）</span></div>
      <div class="kv"><span>执行引擎</span><span>DuckDB 1.x · 列式向量化 · 只读连接</span></div>
    </div>`;
}

/* 从 ECharts option 里取出数值，喂给 3D 柱阵做重排 */
function collectSeriesValues(option) {
  const out = [];
  try {
    (option.series || []).forEach((s) => {
      (s.data || []).forEach((d) => {
        const v = d && typeof d === "object" ? (d.value != null ? d.value : (Array.isArray(d) ? d[d.length - 1] : null)) : d;
        if (typeof v === "number" && isFinite(v)) out.push(v);
      });
    });
  } catch (e) { /* 忽略 */ }
  return out.slice(0, 81);
}

/* ------------------------------------------------------------- 图表 */
async function renderVisual(visual) {
  if (!visual) return;
  if (visual.type === "empty") {
    $("#chart-empty") && ($("#chart-empty").style.display = "flex");
    return;
  }
  $("#stage-rail")?.classList.remove("show");
  const emptyEl = $("#chart-empty");
  emptyEl?.classList.remove("analyzing");
  if (emptyEl) {
    const vals = collectSeriesValues(visual.option);
    if (window.__heroApi) {
      window.__heroApi.reshape(vals);
      window.__heroApi.dolly();
    }
    if (emptyEl.style.display !== "none") {
      emptyEl.classList.add("fading");
      setTimeout(() => {
        emptyEl.style.display = "none";
        emptyEl.classList.remove("fading");
      }, 640);
    }
  }
  $("#chart-wrap").style.display = "none";
  $("#kpi-grid").style.display = "none";

  if (visual.type === "kpi" && visual.kpis) {
    const grid = $("#kpi-grid");
    grid.style.display = "grid";
    grid.innerHTML = visual.kpis.map((k) => `
      <div class="kpi-card">
        <div class="k">${esc(cn(k.label))}</div>
        <div class="n" data-v="${typeof k.value === "number" ? k.value : ""}">${fmt(k.value)}</div>
      </div>`).join("");
    grid.querySelectorAll(".n[data-v]").forEach((el, i) => {
      const to = Number(el.dataset.v);
      if (!isFinite(to) || !el.dataset.v) return;
      const t0 = performance.now(), dur = 1100;
      const ease = (x) => 1 - Math.pow(1 - x, 3);
      function step(now) {
        const k = Math.min(1, (now - t0) / dur);
        el.textContent = fmt(to * ease(k));
        if (k < 1) requestAnimationFrame(step);
      }
      setTimeout(() => requestAnimationFrame(step), i * 80);
    });
    $("#pane-chart").scrollTop = 0;
    return;
  }
  if (!visual.option) return;

  $("#chart-wrap").style.display = "block";
  const cw = $("#chart-wrap");
  if (cw) {
    cw.classList.remove("lift", "scanning");
    void cw.offsetWidth;
    cw.classList.add("lift", "scanning");
    setTimeout(() => cw.classList.remove("scanning"), 1400);
  }
  bindChartTilt();
  const meta = $("#chart-meta");
  meta.style.display = "flex";
  const t = { line: "折线趋势", bar: "柱状对比", pie: "占比结构", scatter: "相关分布", table: "数据明细" }[visual.type] || visual.type;
  meta.innerHTML = `<span>图表类型 <b>${t}</b></span>` +
    (state.result ? `<span>数据点 <b>${state.result.row_count}</b></span>` : "") +
    `<span>查询耗时 <b>${state.result ? state.result.elapsed_ms : "—"} ms</b></span>`;

  if (!window.echarts) {
    try { await ensureEcharts(); } catch (e) { return; }
  }
  const option = decorateOption(JSON.parse(JSON.stringify(visual.option)));
  if (!state.chart) {
    state.chart = echarts.init($("#chart"), null, { renderer: "canvas" });
  }
  option.animationDuration = 700;
  option.animationEasing = "cubicOut";
  state.chart.clear();
  state.chart.setOption(option, true);
  state.chart.off("click");
  state.chart.on("click", onChartClick);
  switchTab("pane-chart");
  setTimeout(() => state.chart?.resize(), 50);
}

function decorateOption(opt) {
  // 统一 tooltip：深色圆角卡片
  opt.tooltip = Object.assign({}, opt.tooltip || {}, {
    backgroundColor: "rgba(11,13,16,.94)",
    borderWidth: 0,
    padding: [9, 12],
    textStyle: { color: "#fff", fontSize: 11.5 },
    extraCssText: "border-radius:9px;box-shadow:0 16px 36px -16px rgba(0,0,0,.6);backdrop-filter:blur(6px)",
    axisPointer: { type: "line", lineStyle: { color: "rgba(26,92,224,.35)", width: 1, type: "dashed" } },
  });
  const axisFmt = (v) => {
    const a = Math.abs(v);
    if (a >= 1e8) return (v / 1e8).toFixed(1) + "亿";
    if (a >= 1e4) return (v / 1e4).toFixed(0) + "万";
    return v;
  };
  const walk = (ax) => {
    if (!ax) return;
    const arr = Array.isArray(ax) ? ax : [ax];
    arr.forEach((a) => {
      if (a.type === "value") {
        a.axisLabel = a.axisLabel || {};
        a.axisLabel.formatter = axisFmt;
      }
    });
  };
  walk(opt.xAxis); walk(opt.yAxis);
  if (opt.tooltip) {
    opt.tooltip.valueFormatter = (v) => (typeof v === "number" ? fmtCell(v) : v);
    opt.tooltip.backgroundColor = "rgba(15,18,24,.95)";
    opt.tooltip.borderColor = "rgba(255,255,255,.12)";
    opt.tooltip.borderWidth = 1;
    opt.tooltip.padding = [9, 12];
    opt.tooltip.textStyle = { color: "#FFFFFF", fontSize: 11.5 };
    opt.tooltip.extraCssText = "box-shadow:0 18px 40px -18px rgba(0,0,0,.55);border-radius:9px;backdrop-filter:blur(8px);";
    if (opt.tooltip.trigger === "axis") {
      opt.tooltip.axisPointer = { type: "shadow", shadowStyle: { color: "rgba(26,92,225,.07)" } };
    }
  }
  (opt.series || []).forEach((s) => {
    if (s.type === "line" && !s.symbol) { s.symbol = "circle"; s.symbolSize = 5; }
    if (s.type === "bar" && !s.itemStyle) s.itemStyle = { borderRadius: [6, 6, 0, 0] };
    if (s.type === "pie") s.itemStyle = { ...(s.itemStyle || {}), borderColor: "#FFFFFF", borderWidth: 2 };
    if (s.name && COLUMN_CN[s.name]) s.name = COLUMN_CN[s.name];
  });
  return opt;
}

/* ------------------------------------------------------------- 表格 */
function renderTable(res) {
  const cols = res.columns;
  $("#table-tools").innerHTML =
    `<span>共 <b>${res.row_count}</b> 行</span>
     <span>·</span><span>已显示 <b id="shown-count">0</b></span>
     <span>·</span><span>执行 ${res.elapsed_ms} ms</span>`;
  const isNum = cols.map((c, i) => res.rows.length && res.rows.every((r) => typeof r[i] === "number"));
  const head = cols.map((c) => `<th>${esc(cn(c))}</th>`).join("");
  $("#table-box").innerHTML =
    `<table><thead><tr>${head}</tr></thead><tbody id="tbody"></tbody></table>
     <div class="more-row" id="more-row" style="display:none">
       <button class="more-btn" id="more-btn">显示更多</button>
     </div>`;
  state.tableShown = 0;
  state.isNum = isNum;
  appendRows(200);
}

function appendRows(count) {
  const tbody = $("#tbody");
  if (!tbody || !state.result) return;
  const rows = state.tableRows;
  const end = Math.min(rows.length, state.tableShown + count);
  const frag = document.createDocumentFragment();
  for (let i = state.tableShown; i < end; i++) {
    const tr = document.createElement("tr");
    rows[i].forEach((v, k) => {
      const td = document.createElement("td");
      if (state.isNum && state.isNum[k]) td.className = "num";
      td.textContent = fmtCell(v);
      tr.appendChild(td);
    });
    frag.appendChild(tr);
  }
  tbody.appendChild(frag);
  state.tableShown = end;
  if ($("#shown-count")) $("#shown-count").textContent = end;
  const more = $("#more-row");
  if (more) more.style.display = end < rows.length ? "flex" : "none";
  if ($("#more-btn")) $("#more-btn").onclick = () => appendRows(500);
}

/* ------------------------------------------------------------- SQL */
function renderSql(sql) {
  const kw = /\b(SELECT|FROM|WHERE|GROUP BY|ORDER BY|LIMIT|LEFT JOIN|INNER JOIN|JOIN|AS|ON|AND|OR|NOT|IN|BETWEEN|CASE|WHEN|THEN|ELSE|END|WITH|NULLIF|HAVING|DESC|ASC|UNION ALL|OVER|PARTITION BY|DISTINCT|COUNT|SUM|AVG|MAX|MIN)\b/g;
  const hl = (text) => {
    let html = esc(text);
    html = html.replace(kw, '<span class="kw">$1</span>');
    html = html.replace(/(&#39;[^&]*?&#39;|'[^']*?')/g, '<span class="str">$1</span>');
    html = html.replace(/\b(\d+(\.\d+)?)\b/g, '<span class="num">$1</span>');
    return html;
  };

  clearTimeout(state._sqlTimer);
  const box = $("#sql-box");
  if (!sql) { box.innerHTML = ""; return; }

  // 打字机效果
  const total = sql.length;
  const step = Math.max(3, Math.ceil(total / 55));
  let i = 0;
  function tick() {
    i = Math.min(total, i + step);
    box.innerHTML = hl(sql.slice(0, i)) + (i < total ? '<span class="sql-caret"></span>' : "");
    if (i < total) state._sqlTimer = setTimeout(tick, 16);
  }
  tick();
}

/* ------------------------------------------------------------- 交互 */
$("#btn-send").onclick = send;
$("#offline-retry").onclick = async () => {
  $("#offline-retry").textContent = "连接中…";
  try {
    const r = await fetch("/api/health", { cache: "no-store" });
    if (!r.ok) throw new Error("bad status");
    hideOffline();
    await boot();
    toast("已重新连接");
  } catch (e) {
    showOffline("仍然连不上。请在项目目录运行：bash scripts/serve.sh");
  } finally {
    $("#offline-retry").textContent = "重试";
  }
};
$("#offline-close").onclick = hideOffline;
setInterval(heartbeat, 15000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) heartbeat(); });

$("#effort-trigger").onclick = (e) => { e.stopPropagation(); toggleEffortPop(); };
$("#effort-pop").onclick = (e) => e.stopPropagation();

/* 滑杆：点击 / 拖动 / 方向键 */
(function bindEffortSlider() {
  const slider = $("#ep-slider");
  const pop = $("#effort-pop");
  if (!slider) return;

  const idxFromX = (clientX) => {
    const r = slider.getBoundingClientRect();
    const p = Math.min(1, Math.max(0, (clientX - r.left) / r.width));
    return Math.round(p * 3);
  };

  let dragging = false;
  slider.addEventListener("pointerdown", (e) => {
    dragging = true;
    pop.classList.add("dragging");
    setEffort(EFFORT_ORDER[idxFromX(e.clientX)]);
    e.preventDefault();
  });
  window.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    setEffort(EFFORT_ORDER[idxFromX(e.clientX)]);
  });
  window.addEventListener("pointerup", () => {
    dragging = false;
    pop.classList.remove("dragging");
  });

  $$("#ep-ticks span").forEach((el) => {
    el.onclick = (e) => { e.stopPropagation(); setEffort(el.dataset.e); };
  });
  $("#ep-reset").onclick = (e) => { e.stopPropagation(); setEffort("standard"); };

  document.addEventListener("keydown", (e) => {
    if (!pop.classList.contains("show")) return;
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const i = EFFORT_ORDER.indexOf(state.effort);
    const next = Math.min(3, Math.max(0, i + (e.key === "ArrowRight" ? 1 : -1)));
    setEffort(EFFORT_ORDER[next]);
  });
})();

window.addEventListener("resize", () => setEffort(state.effort));

$("#pill-dataset").onclick = (e) => { e.stopPropagation(); toggleDsPop(); if ($("#pill-model")) toggleModelPop(false); };
$("#pill-model").onclick = (e) => { e.stopPropagation(); toggleModelPop(); };
$("#model-pop").onclick = (e) => e.stopPropagation();
$("#ds-pop").onclick = (e) => e.stopPropagation();
document.addEventListener("click", () => { toggleDsPop(false); toggleModelPop(false); closeEffortPop(); toggleHist(false); });
$("#btn-upload").onclick = () => $("#file-input").click();
$("#file-input").onchange = (e) => {
  const f = e.target.files && e.target.files[0];
  if (f) uploadFile(f);
  e.target.value = "";
};
$("#input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
});
$("#input").addEventListener("input", (e) => {
  e.target.style.height = "auto";
  e.target.style.height = Math.min(e.target.scrollHeight, 120) + "px";
});

$$(".tab").forEach((t) => t.onclick = () => switchTab(t.dataset.pane));

$("#btn-history").onclick = (e) => { e.stopPropagation(); toggleHist(); };
$("#hist-pop").onclick = (e) => e.stopPropagation();
$("#hist-clear").onclick = (e) => {
  e.stopPropagation();
  localStorage.removeItem("shuyu.history");
  renderHistory();
};
$("#btn-reset").onclick = async () => {
  state.sessionId = "sess-" + Math.random().toString(36).slice(2, 10);
  await fetch(`/api/session/${state.sessionId}/reset`, { method: "POST" });
  $("#chat").innerHTML = "";
  location.reload();
};

$("#btn-copy-sql").onclick = async () => {
  try { await navigator.clipboard.writeText(state.sql); toast("SQL 已复制"); }
  catch { toast("复制失败，请手动选择"); }
};

$("#btn-csv").onclick = () => {
  if (!state.result) return;
  const { columns, rows } = state.result;
  const esc2 = (v) => {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const csv = "\ufeff" + [columns.join(",")].concat(rows.map((r) => r.map(esc2).join(","))).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `shuyu_export_${Date.now()}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
  toast("已导出 " + rows.length + " 行");
};

$("#btn-png").onclick = () => {
  if (!state.chart) return;
  const url = state.chart.getDataURL({ pixelRatio: 3, backgroundColor: "#FFFFFF" });
  const a = document.createElement("a");
  a.href = url;
  a.download = `shuyu_chart_${Date.now()}.png`;
  a.click();
  toast("图表已保存（3 倍高清）");
};

/* 语音输入 */
(function initVoice() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const btn = $("#btn-mic");
  if (!SR) { btn.style.display = "none"; return; }
  let rec = null;
  btn.onclick = () => {
    if (rec) { rec.stop(); return; }
    rec = new SR();
    rec.lang = "zh-CN";
    rec.interimResults = true;
    rec.onstart = () => btn.classList.add("recording");
    rec.onresult = (e) => {
      let txt = "";
      for (let i = e.resultIndex; i < e.results.length; i++) txt += e.results[i][0].transcript;
      $("#input").value = txt;
    };
    rec.onend = () => { btn.classList.remove("recording"); rec = null; };
    rec.onerror = () => toast("语音识别不可用，请使用键盘输入");
    rec.start();
  };
})();

window.addEventListener("resize", () => state.chart?.resize());
/* ============================================================ 图表下钻 */
function onChartClick(p) {
  const raw = p.name || (p.data && (p.data.name || p.data[0])) || "";
  const name = String(raw).trim();
  if (!name) return;
  let series = p.seriesName || "";
  if (/^series\x00/.test(series) || /^series\d+$/.test(series)) series = "";
  state.drill = { name, series };
  state.drillAt = Date.now();
  try { state.chart && state.chart.dispatchAction({ type: "hideTip" }); } catch (e) {}
  const el = $("#drill");
  $("#drill-name").textContent = name;
  $("#drill-meta").textContent = (series ? cn(series) + " · " : "") + "点击下钻";
  el.classList.add("show");
  const ev = (p.event && p.event.event) || null;
  const x0 = ev ? ev.clientX : window.innerWidth / 2;
  const y0 = ev ? ev.clientY : window.innerHeight / 2;
  el.style.left = Math.min(x0 + 14, window.innerWidth - 210) + "px";
  el.style.top = Math.min(y0 + 14, window.innerHeight - 100) + "px";
}

function hideDrill() {
  $("#drill")?.classList.remove("show");
  state.drill = null;
}

function drillTo() {
  const d = state.drill;
  if (!d || state.busy) return;
  hideDrill();
  const metric = (cn(d.series) || "").replace(/（.*?）/g, "");
  const q = metric
    ? `只看「${d.name}」的${metric}，按时间看变化趋势`
    : `只看「${d.name}」，按时间看变化趋势`;
  $("#input").value = q;
  send();
}

/* ============================================================ 表结构 */
async function openSchema() {
  toggleDsPop(false);
  $("#schema-modal").classList.add("show");
  $("#schema-body").innerHTML = '<div class="sch-loading" style="color:#9AA0A8;font-size:12px;padding:20px 0">加载中…</div>';
  try {
    const r = await fetch(`/api/datasets/${state.datasetId}/schema`);
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || "加载失败");
    $("#schema-title").textContent = d.dataset.name;
    $("#schema-sub").textContent =
      `${d.tables.length} 张表 · 这些字段说明会被检索并注入提示词`;
    $("#schema-body").innerHTML = d.tables.map((t) => `
      <div class="sch-table">
        <div class="sch-head">
          <span class="sch-name">${esc(t.table)}</span>
          <span class="sch-cn">${esc(t.cn || "")}</span>
          <span class="sch-rows">${fmt(t.rows || 0)} 行 · ${t.columns.length} 字段</span>
        </div>
        ${t.columns.map((c) => `<div class="sch-col">
            <span class="cn">${esc(c.name)}</span>
            <span class="ty">${esc(c.type || "")}</span>
            <span class="ds">${esc(c.desc || "")}</span>
          </div>`).join("")}
      </div>`).join("");
  } catch (e) {
    $("#schema-body").innerHTML =
      `<div style="color:#B4362A;font-size:12px;padding:20px 0">加载失败：${esc(e.message)}</div>`;
  }
}

function closeSchema() { $("#schema-modal").classList.remove("show"); }

/* ============================================================ 导出分析报告 */
function mdToHtml(text) {
  return String(text || "").split("\n").map((line) => {
    const t = esc(line).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    if (!t.trim()) return "";
    if (/^[•·]\s?/.test(line)) return `<p class="li">${t}</p>`;
    return `<p>${t}</p>`;
  }).join("");
}

function exportReport() {
  if (!state.result) { toast("还没有可导出的分析结果"); return; }
  const now = new Date();
  const stamp = `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, "0")}${String(now.getDate()).padStart(2, "0")}`;
  const chartImg = state.chart
    ? state.chart.getDataURL({ pixelRatio: 2, backgroundColor: "#ffffff" })
    : "";
  const cols = state.result.columns;
  const rows = state.tableRows.slice(0, 20);
  const head = cols.map((c) => `<th>${esc(cn(c))}</th>`).join("");
  const body = rows.map((r) => "<tr>" + r.map((v) => `<td>${esc(fmtCell(v))}</td>`).join("") + "</tr>").join("");

  const html = `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>${esc(state.lastTitle || "分析报告")} · 数语</title>
<style>
  :root { --ink:#0B0D10; --muted:#6B7280; --line:#E9E9E4; }
  * { box-sizing: border-box; }
  body { margin: 0; padding: 56px 24px; background: #FAFAF8; color: var(--ink);
    font-family: "PingFang SC","Hiragino Sans GB","Microsoft YaHei",-apple-system,sans-serif; }
  .page { max-width: 780px; margin: 0 auto; background: #fff; border: 1px solid var(--line);
    border-radius: 12px; padding: 44px 48px 36px; }
  .brand { display: flex; align-items: center; gap: 9px; font-size: 13px; color: var(--muted); }
  .brand i { width: 22px; height: 22px; border-radius: 6px; background: var(--ink); display: inline-grid; place-items: center; }
  .brand i svg { width: 13px; }
  h1 { font-size: 24px; letter-spacing: -.03em; margin: 22px 0 6px; line-height: 1.35; }
  .q { font-size: 13px; color: var(--muted); margin: 0 0 4px; }
  .meta { display: flex; gap: 18px; flex-wrap: wrap; font-size: 11.5px; color: #9AA0A8;
    margin: 14px 0 0; padding-bottom: 18px; border-bottom: 1px solid var(--line); }
  .meta b { color: #3F4653; font-weight: 600; }
  h2 { font-size: 12px; text-transform: uppercase; letter-spacing: .1em; color: #9AA0A8;
    margin: 28px 0 10px; font-weight: 600; }
  .insight p { font-size: 13.5px; line-height: 1.85; color: #33383F; margin: 6px 0; }
  .insight p.li { padding-left: 14px; position: relative; }
  .insight p.li::before { content: "•"; position: absolute; left: 2px; color: #1A5CE0; }
  img.chart { width: 100%; border: 1px solid var(--line); border-radius: 8px; margin-top: 4px; }
  pre { background: #FCFCFA; border: 1px solid var(--line); border-radius: 8px;
    padding: 14px 16px; font-size: 11.5px; line-height: 1.85; overflow: auto; white-space: pre-wrap;
    font-family: "SF Mono",Menlo,Consolas,monospace; color: #262B33; }
  table { width: 100%; border-collapse: collapse; font-size: 11.5px; margin-top: 4px; }
  th, td { padding: 7px 10px; border-bottom: 1px solid #F1F1EC; text-align: left; white-space: nowrap; }
  th { background: #F7F7F4; color: var(--muted); font-weight: 600; font-size: 10.5px;
    text-transform: uppercase; letter-spacing: .05em; }
  td { color: #33383F; font-variant-numeric: tabular-nums; }
  .foot { margin-top: 30px; padding-top: 14px; border-top: 1px solid var(--line);
    font-size: 10.5px; color: #9AA0A8; display: flex; justify-content: space-between; }
  @media print { body { background: #fff; padding: 0; } .page { border: 0; border-radius: 0; padding: 0; } }
</style></head><body><div class="page">
  <div class="brand"><i><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round"><path d="M6 18V11"/><path d="M12 18V6"/><path d="M18 18V14"/></svg></i>数语 · 数据分析报告</div>
  <h1>${esc(state.lastTitle || "分析结果")}</h1>
  <p class="q">${esc(state.lastExplain || "")}</p>
  <div class="meta">
    <span>问题 <b>${esc(state.lastQuestion)}</b></span>
    <span>数据源 <b>${esc(($("#ds-name") || {}).textContent || "")}</b></span>
    <span>生成时间 <b>${now.toLocaleString("zh-CN")}</b></span>
    <span>执行 <b>${state.result.row_count} 行 / ${state.result.elapsed_ms} ms</b></span>
  </div>
  <h2>结论</h2>
  <div class="insight">${mdToHtml(state.agentBuffer)}</div>
  ${chartImg ? `<h2>图表</h2><img class="chart" src="${chartImg}" alt="图表">` : ""}
  <h2>查询语句</h2>
  <pre>${esc(state.sql)}</pre>
  <h2>数据（前 ${rows.length} 行）</h2>
  <table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>
  <div class="foot"><span>由「数语」自然语言数据分析智能体生成</span><span>shuyu · ${stamp}</span></div>
</div></body></html>`;

  const blob = new Blob([html], { type: "text/html;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `数语分析报告-${(state.lastTitle || "分析").replace(/[\\/:*?"<>|]/g, "")}-${stamp}.html`;
  a.click();
  URL.revokeObjectURL(a.href);
  toast("报告已导出（浏览器可直接打印为 PDF）");
}

/* ============================================================ 绑定 */
$("#btn-report").onclick = exportReport;
$("#btn-schema").onclick = openSchema;
$("#schema-close").onclick = closeSchema;
$("#schema-modal").onclick = (e) => { if (e.target.id === "schema-modal") closeSchema(); };
$("#drill-go").onclick = drillTo;
$("#drill-cancel").onclick = hideDrill;
document.addEventListener("click", (e) => {
  const d = $("#drill");
  if (!d || !d.classList.contains("show")) return;
  // 刚由图表点击打开的那一下，不要被这次冒泡立刻关掉
  if (state.drillAt && Date.now() - state.drillAt < 260) return;
  if (!d.contains(e.target)) hideDrill();
});
document.addEventListener("keydown", (e) => {

  if (e.key === "Escape") { toggleDsPop(false); toggleModelPop(false); closeEffortPop(); toggleHist(false); closeSchema(); hideDrill(); }
});


/* ============================================================ 模型切换 */
async function loadModels() {
  try {
    const d = await fetch("/api/models").then((r) => r.json());
    state.models = d.items || [];
    if (!state.model || !state.models.some((m) => m.id === state.model)) {
      state.model = d.default || (state.models[0] && state.models[0].id) || "";
      if (state.model) localStorage.setItem("shuyu.model", state.model);
    }
    renderModels();
  } catch (e) { /* 离线时静默 */ }
}

function renderModels() {
  const cur = state.models.find((m) => m.id === state.model);
  $("#model-label").textContent = cur ? cur.label : (state.model || "模型");
  if ($("#model-tag")) $("#model-tag").textContent = state.model || "llm";
  const list = $("#model-list");
  if (!list) return;
  list.innerHTML = "";
  state.models.forEach((m) => {
    const el = document.createElement("div");
    el.className = "model-item" + (m.id === state.model ? " active" : "");
    el.innerHTML = `
      <div class="mi">${esc((m.label || "M").slice(0, 1))}</div>
      <div>
        <div class="mn">${esc(m.label || m.id)}</div>
        <div class="md">${esc(m.desc || m.id)}</div>
      </div>
      ${m.id === state.model ? '<div class="tick">✓</div>' : ""}`;
    el.onclick = () => {
      state.model = m.id;
      localStorage.setItem("shuoyu.model", m.id);
      localStorage.setItem("shuyu.model", m.id);
      renderModels();
      toggleModelPop(false);
      toast("已切换到 " + (m.label || m.id));
    };
    list.appendChild(el);
  });
}

function toggleModelPop(show) {
  const pop = $("#model-pop");
  const next = show === undefined ? !pop.classList.contains("show") : show;
  pop.classList.toggle("show", next);
  if (next) toggleDsPop(false);
}

/* ============================================================ 3D 主视觉 */
let hero = null;

function initHero3D() {
  const canvas = document.getElementById("gl");
  const wrap = document.getElementById("hero3d");
  if (!canvas || !wrap || !window.THREE) return;
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  } catch (e) {
    wrap.style.display = "none";
    return;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setClearColor(0xffffff, 1);
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.shadowMap.enabled = false;

  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0xffffff, 32, 60);

  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
  camera.position.set(1.2, 8.6, 14.2);
  camera.lookAt(3.0, 1.0, 0);

  scene.add(new THREE.AmbientLight(0xffffff, 0.78));
  const key = new THREE.DirectionalLight(0xffffff, 0.72);
  key.position.set(6, 15, 9);
  scene.add(key);
  const fill = new THREE.DirectionalLight(0x9db6e0, 0.5);
  fill.position.set(-9, 6, -7);
  scene.add(fill);
  const rim = new THREE.DirectionalLight(0xdfe9ff, 0.35);
  rim.position.set(1, 4, -12);
  scene.add(rim);

  /* ---------- 程序化工作室环境：让玻璃有真实反射 ---------- */
  try {
    const pmrem = new THREE.PMREMGenerator(renderer);
    const ec = document.createElement("canvas");
    ec.width = 512; ec.height = 256;
    const eg = ec.getContext("2d");
    const lg = eg.createLinearGradient(0, 0, 0, 256);
    lg.addColorStop(0, "#ffffff");
    lg.addColorStop(0.42, "#f2f6fc");
    lg.addColorStop(0.56, "#e2e9f5");
    lg.addColorStop(1, "#c6d1e2");
    eg.fillStyle = lg; eg.fillRect(0, 0, 512, 256);
    const blob = (x, y, r, alpha) => {
      const rg = eg.createRadialGradient(x, y, 0, x, y, r);
      rg.addColorStop(0, "rgba(255,255,255," + alpha + ")");
      rg.addColorStop(1, "rgba(255,255,255,0)");
      eg.fillStyle = rg; eg.fillRect(0, 0, 512, 256);
    };
    blob(110, 62, 120, 0.95);
    blob(372, 86, 96, 0.8);
    blob(250, 205, 150, 0.4);
    const et = new THREE.CanvasTexture(ec);
    et.mapping = THREE.EquirectangularReflectionMapping;
    const env = pmrem.fromEquirectangular(et).texture;
    scene.environment = env;
    et.dispose();
    pmrem.dispose();
  } catch (e) { /* 环境贴图不可用时退回纯光照 */ }

  /* 接触阴影：一张径向渐变贴图，每根柱子脚下放一片，比 shadowMap 更可控也更柔和 */
  const sc = document.createElement("canvas");
  sc.width = sc.height = 256;
  const sctx = sc.getContext("2d");
  const sg = sctx.createRadialGradient(128, 128, 2, 128, 128, 124);
  sg.addColorStop(0, "rgba(12,18,30,.30)");
  sg.addColorStop(0.35, "rgba(12,18,30,.17)");
  sg.addColorStop(0.7, "rgba(12,18,30,.05)");
  sg.addColorStop(1, "rgba(12,18,30,0)");
  sctx.fillStyle = sg;
  sctx.fillRect(0, 0, 256, 256);
  const shadowMap = new THREE.CanvasTexture(sc);
  const shadowGeo = new THREE.PlaneGeometry(1.5, 1.5);
  const shadowMat = new THREE.MeshBasicMaterial({
    map: shadowMap, transparent: true, opacity: 0.9, depthWrite: false,
  });

  /* 圆角柱体：圆角矩形挤出 + 倒角，比纯方块精致得多 */
  const half = 0.432, rad = 0.13;
  const shape = new THREE.Shape();
  shape.moveTo(-half + rad, -half);
  shape.lineTo(half - rad, -half);
  shape.quadraticCurveTo(half, -half, half, -half + rad);
  shape.lineTo(half, half - rad);
  shape.quadraticCurveTo(half, half, half - rad, half);
  shape.lineTo(-half + rad, half);
  shape.quadraticCurveTo(-half, half, -half, half - rad);
  shape.lineTo(-half, -half + rad);
  shape.quadraticCurveTo(-half, -half, -half + rad, -half);
  const barGeo = new THREE.ExtrudeGeometry(shape, {
    depth: 1, bevelEnabled: true, bevelSize: 0.03,
    bevelThickness: 0.03, bevelSegments: 5, curveSegments: 16,
  });
  barGeo.rotateX(-Math.PI / 2);
  barGeo.computeVertexNormals();

  const glassMat = new THREE.MeshPhysicalMaterial({
    color: 0x9CB3D6, roughness: 0.3, metalness: 0.06,
    clearcoat: 0.9, clearcoatRoughness: 0.2,
    envMapIntensity: 0.34,
    iridescence: 0.12, iridescenceIOR: 1.18, iridescenceThicknessRange: [100, 380],
  });
  const hotMat = new THREE.MeshPhysicalMaterial({
    color: 0x1a5ce0, roughness: 0.24, metalness: 0.16,
    clearcoat: 1, clearcoatRoughness: 0.14,
    envMapIntensity: 0.5,
    iridescence: 0.18, iridescenceIOR: 1.22, iridescenceThicknessRange: [120, 420],
  });

  const edgeGeo = new THREE.EdgesGeometry(barGeo, 30);
  const edgeMat = new THREE.LineBasicMaterial({
    color: 0x93a8c8, transparent: true, opacity: 0.16,
  });

  const group = new THREE.Group();
  scene.add(group);

  const N = 9, step = 1.0;
  const bars = [];
  const shadows = [];
  const haloGeo = new THREE.RingGeometry(0.7, 0.8, 64);
  const haloMat = new THREE.MeshBasicMaterial({
    color: 0x2C6BF0, transparent: true, opacity: 0.4,
    side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false,
  });
  const halos = [];
  for (let i = 0; i < N; i++) {
    for (let j = 0; j < N; j++) {
      const d = Math.hypot(i - 4, j - 4);
      const hot = (i === 3 && j === 5) || (i === 6 && j === 2);
      const m = new THREE.Mesh(barGeo, hot ? hotMat : glassMat);
      m.castShadow = true;
      m.receiveShadow = true;
      m.position.set((i - (N - 1) / 2) * step, 0, (j - (N - 1) / 2) * step);
      const noise = ((Math.sin(i * 12.9898 + j * 78.233) * 43758.5453) % 1 + 1) % 1;
      m.userData = {
        phase: d * 0.7 + i * 0.22,
        amp: 0.35 + noise * 1.45,
        hot,
        delay: d * 0.055 + Math.random() * 0.08,
      };
      if (hot) {
        const hl = new THREE.Mesh(haloGeo, haloMat.clone());
        hl.rotation.x = -Math.PI / 2;
        hl.position.set(m.position.x, 0.014, m.position.z);
        group.add(hl);
        halos.push(hl);
      }
      if (!hot) m.add(new THREE.LineSegments(edgeGeo, edgeMat));
      group.add(m);
      const sh = new THREE.Mesh(shadowGeo, shadowMat);
      sh.rotation.x = -Math.PI / 2;
      sh.position.set(m.position.x, 0.004, m.position.z);
      sh.userData.base = 0.8 + ((i * 5 + j * 3) % 4) * 0.12;
      group.add(sh);
      shadows.push(sh);
      bars.push(m);
    }
  }
  /* 地面光池：柱阵下方一层柔和反光 */
  const poolC = document.createElement("canvas");
  poolC.width = poolC.height = 256;
  const pctx = poolC.getContext("2d");
  const pg2 = pctx.createRadialGradient(128, 128, 8, 128, 128, 126);
  pg2.addColorStop(0, "rgba(226,236,252,.55)");
  pg2.addColorStop(0.55, "rgba(232,240,252,.18)");
  pg2.addColorStop(1, "rgba(255,255,255,0)");
  pctx.fillStyle = pg2;
  pctx.fillRect(0, 0, 256, 256);
  const pool = new THREE.Mesh(
    new THREE.PlaneGeometry(12, 12),
    new THREE.MeshBasicMaterial({
      map: new THREE.CanvasTexture(poolC), transparent: true,
      opacity: 0.32, depthWrite: false,
    })
  );
  pool.rotation.x = -Math.PI / 2;
  pool.position.y = 0.002;
  group.add(pool);

  group.position.set(3.3, -0.7, 0);

  /* ---------- 光带：缓慢扫过柱阵的一道柔光 ---------- */
  const sweepTex = (() => {
    const c = document.createElement("canvas");
    c.width = 256; c.height = 64;
    const g = c.getContext("2d");
    const grad = g.createLinearGradient(0, 0, 256, 0);
    grad.addColorStop(0, "rgba(255,255,255,0)");
    grad.addColorStop(0.42, "rgba(255,255,255,.55)");
    grad.addColorStop(0.5, "rgba(255,255,255,.85)");
    grad.addColorStop(0.58, "rgba(255,255,255,.55)");
    grad.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, 256, 64);
    const t = new THREE.CanvasTexture(c);
    t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
    return t;
  })();
  const sweep = new THREE.Mesh(
    new THREE.PlaneGeometry(9, 16),
    new THREE.MeshBasicMaterial({
      map: sweepTex, transparent: true, opacity: 0.5,
      blending: THREE.AdditiveBlending, depthWrite: false,
    })
  );
  sweep.rotation.x = -Math.PI / 2;
  sweep.position.y = 0.02;
  group.add(sweep);

  /* ---------- 光晕：重点柱脚下的一圈呼吸环 ---------- */

  /* ---------- 浮尘：柱阵上方缓慢漂移的数据点 ---------- */
  const MOTES = 90;
  const moteGeo = new THREE.BufferGeometry();
  const motePos = new Float32Array(MOTES * 3);
  const moteSeed = new Float32Array(MOTES);
  for (let i = 0; i < MOTES; i++) {
    motePos[i * 3] = (Math.random() - 0.5) * 13;
    motePos[i * 3 + 1] = 0.4 + Math.random() * 4.2;
    motePos[i * 3 + 2] = (Math.random() - 0.5) * 13;
    moteSeed[i] = Math.random() * Math.PI * 2;
  }
  moteGeo.setAttribute("position", new THREE.BufferAttribute(motePos, 3));
  const motes = new THREE.Points(moteGeo, new THREE.PointsMaterial({
    color: 0xA8C0EA, size: 0.042, transparent: true, opacity: 0.45,
    sizeAttenuation: true, depthWrite: false,
  }));
  group.add(motes);

  let dollyT = 0;                   // 镜头推近系数 1→0
  let reshapeAt = 0;                // 重排动画起点
  window.__heroApi = {
    reshape(vals) {
      if (!vals || !vals.length) return;
      const max = Math.max.apply(null, vals.map((v) => Math.abs(v)).concat([1]));
      bars.forEach((m, i) => {
        const v = Math.abs(vals[i % vals.length]) / max;
        m.userData.amp = 0.3 + v * 1.9;
        m.userData.phase = (i % 9) * 0.42 + Math.floor(i / 9) * 0.3;
      });
      reshapeAt = performance.now();
    },
    dolly() { dollyT = 1; },
  };

  let assemble = 0;                 // 0→1 入场组装进度
  const ASSEMBLE_MS = 1500;

  const mouse = { x: 0, y: 0, tx: 0, ty: 0 };
  const pane = document.getElementById("pane-chart");
  if (pane) {
    pane.addEventListener("mousemove", (e) => {
      const r = pane.getBoundingClientRect();
      mouse.tx = (e.clientX - r.left) / r.width - 0.5;
      mouse.ty = (e.clientY - r.top) / r.height - 0.5;
    });
  }

  /* ---------- 景深：先渲到带深度纹理的 RT，再做按弥散圆加权的模糊 ---------- */
  let rt = null, postScene = null, postCam = null, postMat = null;
  try {
    rt = new THREE.WebGLRenderTarget(1, 1);
    rt.depthTexture = new THREE.DepthTexture(1, 1);
    rt.depthTexture.type = THREE.UnsignedIntType;
    rt.depthTexture.format = THREE.DepthFormat;

    postMat = new THREE.ShaderMaterial({
      uniforms: {
        tColor: { value: rt.texture },
        tDepth: { value: rt.depthTexture },
        resolution: { value: new THREE.Vector2(1, 1) },
        camNear: { value: camera.near },
        camFar: { value: camera.far },
        focus: { value: 14.6 },
        range: { value: 6.2 },
        maxBlur: { value: 4.2 },
      },
      vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }",
      fragmentShader: [
        "uniform sampler2D tColor; uniform sampler2D tDepth;",
        "uniform vec2 resolution; uniform float camNear, camFar, focus, range, maxBlur;",
        "varying vec2 vUv;",
        "float lin(float d){ float z = d * 2.0 - 1.0; return (2.0 * camNear * camFar) / (camFar + camNear - z * (camFar - camNear)); }",
        "void main(){",
        "  vec3 base = texture2D(tColor, vUv).rgb;",
        "  float z = lin(texture2D(tDepth, vUv).x);",
        "  float coc = clamp(abs(z - focus) / range, 0.0, 1.0);",
        "  if (coc < 0.02) { gl_FragColor = vec4(base, 1.0); return; }",
        "  vec2 texel = 1.0 / resolution;",
        "  vec3 sum = base; float wsum = 1.0;",
        "  for (int i = 0; i < 10; i++) {",
        "    float ang = float(i) * 0.6283185;",
        "    float rad = (0.32 + 0.68 * float(i) / 10.0) * coc * maxBlur;",
        "    vec2 off = vec2(cos(ang), sin(ang)) * rad * texel;",
        "    sum += texture2D(tColor, vUv + off).rgb; wsum += 1.0;",
        "  }",
        "  gl_FragColor = vec4(sum / wsum, 1.0);",
        "}",
      ].join("\n"),
      depthTest: false, depthWrite: false,
    });
    postScene = new THREE.Scene();
    postCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    postScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), postMat));
  } catch (e) {
    rt = null;
  }
  window.__heroRT = rt;

  function resize() {
    const w = wrap.clientWidth || 800;
    const h = wrap.clientHeight || 500;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    if (rt && postMat) {
      const pr = renderer.getPixelRatio();
      rt.setSize(Math.round(w * pr), Math.round(h * pr));
      postMat.uniforms.resolution.value.set(w * pr, h * pr);
    }
  }
  resize();
  window.addEventListener("resize", resize);

  const clock = new THREE.Clock();
  const _t3d = performance.now();
  function frame() {
    requestAnimationFrame(frame);
    const el = document.getElementById("chart-empty");
    if (!el || el.offsetParent === null) return;
    const t = clock.getElapsedTime();
    if (assemble < 1) assemble = Math.min(1, (performance.now() - _t3d) / ASSEMBLE_MS);
    if (dollyT > 0) {
      dollyT = Math.max(0, dollyT - 0.022);
      camera.position.z = 14.2 - dollyT * 2.6;
      camera.updateProjectionMatrix();
    } else if (camera.position.z !== 14.2) {
      camera.position.z = 14.2;
    }
    for (const m of bars) {
      const u = m.userData;
      const wave = 0.5 + 0.5 * Math.sin(t * 0.42 + u.phase);
      const grow = Math.min(1, Math.max(0, (assemble - u.delay) / 0.55));
      const eased = 1 - Math.pow(1 - grow, 3);
      m.scale.y = (0.28 + u.amp * wave) * eased;
    }
    for (const sh of shadows) {
      const s2 = sh.userData.base * (0.96 + mouse.y * 0.06);
      sh.scale.set(s2, s2, 1);
    }

    // 光带：水平来回扫，两端淡出
    const sw = Math.sin(t * 0.32);
    sweep.position.x = sw * 4.2;
    sweep.material.opacity = 0.38 * Math.pow(Math.cos(sw * 1.57), 2) + 0.06;

    // 光环：呼吸
    halos.forEach((h, i) => {
      const pulse = 0.5 + 0.5 * Math.sin(t * 1.6 + i * 1.7);
      h.scale.setScalar(1 + pulse * 0.32);
      h.material.opacity = 0.42 * (1 - pulse * 0.6);
    });

    // 浮尘：缓慢上浮 + 横向摆动
    const arr = moteGeo.attributes.position.array;
    for (let i = 0; i < MOTES; i++) {
      arr[i * 3 + 1] += 0.0008;
      arr[i * 3] += Math.sin(t * 0.35 + moteSeed[i]) * 0.0007;
      if (arr[i * 3 + 1] > 4.8) arr[i * 3 + 1] = 0.3;
    }
    moteGeo.attributes.position.needsUpdate = true;
    motes.rotation.y = t * 0.02;
    mouse.x += (mouse.tx - mouse.x) * 0.045;
    mouse.y += (mouse.ty - mouse.y) * 0.045;
    group.rotation.y = -0.46 + Math.sin(t * 0.08) * 0.05 + mouse.x * 0.22;
    group.rotation.x = 0.015 + mouse.y * 0.045;
    camera.position.y = 8.6 + mouse.y * 0.45;
    camera.lookAt(3.0, 1.0, 0);
    if (rt && postScene && postCam) {
      renderer.setRenderTarget(rt);
      renderer.render(scene, camera);
      renderer.setRenderTarget(null);
      renderer.render(postScene, postCam);
    } else {
      renderer.render(scene, camera);
    }
  }
  frame();
  requestAnimationFrame(() => wrap.classList.add("ready"));
}

/* ============================================================ 图表卡片微倾斜 */
let _tiltBound = false;
function bindChartTilt() {
  const box = $("#chart-wrap");
  if (!box || _tiltBound) return;
  _tiltBound = true;
  box.style.transformStyle = "preserve-3d";
  box.style.willChange = "transform";
  box.addEventListener("mousemove", (e) => {
    const r = box.getBoundingClientRect();
    const dx = (e.clientX - (r.left + r.width / 2)) / (r.width / 2);
    const dy = (e.clientY - (r.top + r.height / 2)) / (r.height / 2);
    box.style.transition = "transform .12s ease-out";
    box.style.transform = `perspective(1400px) rotateY(${(dx * 1.1).toFixed(2)}deg) rotateX(${(-dy * 0.9).toFixed(2)}deg)`;
  });
  box.addEventListener("mouseleave", () => {
    box.style.transition = "transform .5s cubic-bezier(.16,1,.3,1)";
    box.style.transform = "none";
  });
}

/* ============================================================ 推理强度 */
async function loadEfforts() {
  try {
    const d = await fetch("/api/efforts").then((r) => r.json());
    state.efforts = d.items || [];
    const valid = state.efforts.some((x) => x.id === state.effort);
    setEffort(valid ? state.effort : (d.default || "standard"));
  } catch (e) { /* 离线静默 */ }
}

const EFFORT_ORDER = ["fast", "standard", "deep", "max"];
let epPos = 1 / 3;            // 滑杆连续位置 0..1

/* ---------- 轨道上的星点 ---------- */
const epSpark = (() => {
  const cvs = document.getElementById("ep-spark");
  let ctx = null, w = 0, h = 0, raf = 0, parts = [], level = 1, fill = 0.33;
  function resize() {
    if (!cvs) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = cvs.clientWidth; h = cvs.clientHeight;
    cvs.width = w * dpr; cvs.height = h * dpr;
    ctx = cvs.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  function loop() {
    if (!ctx) return;
    ctx.clearRect(0, 0, w, h);
    const fw = Math.max(0, w * fill);
    const rate = level === 3 ? 2.4 : (level === 2 ? 0.6 : 0);
    for (let k = 0; k < rate; k++) {
      if (fw < 24) break;
      parts.push({
        x: Math.random() * (fw - 12) + 6,
        y: h * (0.25 + Math.random() * 0.55),
        r: 0.6 + Math.random() * (level === 3 ? 1.8 : 1.1),
        vy: -0.14 - Math.random() * 0.22,
        vx: (Math.random() - 0.5) * 0.16,
        a: 0.6 + Math.random() * 0.4,
      });
    }
    for (let i = parts.length - 1; i >= 0; i--) {
      const p = parts[i];
      p.x += p.vx; p.y += p.vy; p.a -= 0.012;
      if (p.a <= 0 || p.y < -4) { parts.splice(i, 1); continue; }
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(255,255,255," + p.a.toFixed(3) + ")";
      ctx.fill();
    }
    raf = requestAnimationFrame(loop);
  }
  if (cvs) { resize(); window.addEventListener("resize", resize); loop(); }
  return {
    set(lv, f) { level = lv; fill = f; if (lv < 2) parts = []; },
    refresh() { resize(); },
  };
})();

/* 只更新界面，不写状态 */
function paintEffort(level, pos, animate) {
  const key = EFFORT_ORDER[level];
  const meta = state.efforts.find((x) => x.id === key) || {};
  const pop = $("#effort-pop");
  if (pop) pop.dataset.e = key;
  const fill = $("#ep-fill");
  const knob = $("#ep-knob");
  if (fill && knob) {
    const tr = animate ? "" : "none";
    fill.style.transition = tr ? "" : "background .35s ease, box-shadow .35s";
    fill.style.width = (pos * 100).toFixed(2) + "%";
    knob.style.transition = animate ? "" : "box-shadow .2s";
    knob.style.left = (pos * 100).toFixed(2) + "%";
  }
  const name = $("#ep-name");
  if (name) name.textContent = meta.label || key;
  const model = $("#ep-model");
  if (model) {
    const m = (state.models || []).find((x) => x.id === state.model);
    model.textContent = (m ? m.label : "DeepSeek V3") + " ›";
  }
  epSpark.set(level, pos);
}

/* 提交一个档位（写状态 + 触发后端语义） */
function setEffort(id, animate = true) {
  const key = EFFORT_ORDER.includes(id) ? id : "standard";
  const level = EFFORT_ORDER.indexOf(key);
  if (key !== state.effort) {
    state.effort = key;
    localStorage.setItem("shuyu.effort", key);
  }
  epPos = level / 3;
  const meta = state.efforts.find((x) => x.id === key) || {};
  const trigger = $("#effort-trigger");
  if (trigger) {
    trigger.dataset.e = key;
    const label = $("#effort-label");
    if (label) label.textContent = meta.label || key;
  }
  const desc = $("#effort-desc");
  if (desc) desc.textContent = meta.desc || "";
  paintEffort(level, epPos, animate);
}

function openEffortPop() {
  const pop = $("#effort-pop");
  if (!pop) return;
  pop.classList.add("show");
  $("#effort-trigger")?.classList.add("open");
  toggleDsPop(false);
  toggleModelPop(false);
  setEffort(state.effort, false);
  setTimeout(() => epSpark.refresh(), 30);
}

function closeEffortPop() {
  $("#effort-pop")?.classList.remove("show");
  $("#effort-trigger")?.classList.remove("open");
}

function toggleEffortPop() {
  const shown = $("#effort-pop")?.classList.contains("show");
  if (shown) closeEffortPop(); else openEffortPop();
}

/* 滑杆：连续拖动，松手吸附到最近档位 */
(function bindEffortSlider() {
  const slider = $("#ep-slider");
  const pop = $("#effort-pop");
  if (!slider) return;
  let dragging = false;

  const posFromX = (clientX) => {
    const r = slider.getBoundingClientRect();
    return Math.min(1, Math.max(0, (clientX - r.left) / r.width));
  };
  const apply = (pos, commit) => {
    const level = Math.round(pos * 3);
    paintEffort(level, pos, false);
    if (commit) {
      state.effort = EFFORT_ORDER[level];
      localStorage.setItem("shuyu.effort", state.effort);
      const meta = state.efforts.find((x) => x.id === state.effort) || {};
      const tr = $("#effort-trigger");
      if (tr) {
        tr.dataset.e = state.effort;
        const label = $("#effort-label");
        if (label) label.textContent = meta.label || state.effort;
      }
      const desc = $("#effort-desc");
      if (desc) desc.textContent = meta.desc || "";
    }
  };

  slider.addEventListener("pointerdown", (e) => {
    dragging = true;
    pop.classList.add("dragging");
    slider.setPointerCapture?.(e.pointerId);
    apply(posFromX(e.clientX), true);
    e.preventDefault();
  });
  window.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    apply(posFromX(e.clientX), true);
  });
  window.addEventListener("pointerup", () => {
    if (!dragging) return;
    dragging = false;
    pop.classList.remove("dragging");
    setEffort(state.effort, true);   // 吸附
  });

  $("#ep-reset").onclick = (e) => { e.stopPropagation(); setEffort("standard"); };

  document.addEventListener("keydown", (e) => {
    if (!pop.classList.contains("show")) return;
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const i = EFFORT_ORDER.indexOf(state.effort);
    setEffort(EFFORT_ORDER[Math.min(3, Math.max(0, i + (e.key === "ArrowRight" ? 1 : -1)))]);
  });
})();

$("#effort-trigger").onclick = (e) => { e.stopPropagation(); toggleEffortPop(); };
$("#effort-pop").onclick = (e) => e.stopPropagation();
window.addEventListener("resize", () => setEffort(state.effort, false));

$("#pill-dataset").onclick = (e) => { e.stopPropagation(); toggleDsPop(); if ($("#pill-model")) toggleModelPop(false); };
$("#pill-model").onclick = (e) => { e.stopPropagation(); toggleModelPop(); };
$("#model-pop").onclick = (e) => e.stopPropagation();
$("#ds-pop").onclick = (e) => e.stopPropagation();
document.addEventListener("click", () => { toggleDsPop(false); toggleModelPop(false); closeEffortPop(); toggleHist(false); });
$("#btn-upload").onclick = () => $("#file-input").click();
$("#file-input").onchange = (e) => {
  const f = e.target.files && e.target.files[0];
  if (f) uploadFile(f);
  e.target.value = "";
};
$("#input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
});
$("#input").addEventListener("input", (e) => {
  e.target.style.height = "auto";
  e.target.style.height = Math.min(e.target.scrollHeight, 120) + "px";
});

$$(".tab").forEach((t) => t.onclick = () => switchTab(t.dataset.pane));

$("#btn-history").onclick = (e) => { e.stopPropagation(); toggleHist(); };
$("#hist-pop").onclick = (e) => e.stopPropagation();
$("#hist-clear").onclick = (e) => {
  e.stopPropagation();
  localStorage.removeItem("shuyu.history");
  renderHistory();
};
$("#btn-reset").onclick = async () => {
  state.sessionId = "sess-" + Math.random().toString(36).slice(2, 10);
  await fetch(`/api/session/${state.sessionId}/reset`, { method: "POST" });
  $("#chat").innerHTML = "";
  location.reload();
};

$("#btn-copy-sql").onclick = async () => {
  try { await navigator.clipboard.writeText(state.sql); toast("SQL 已复制"); }
  catch { toast("复制失败，请手动选择"); }
};

$("#btn-csv").onclick = () => {
  if (!state.result) return;
  const { columns, rows } = state.result;
  const esc2 = (v) => {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const csv = "\ufeff" + [columns.join(",")].concat(rows.map((r) => r.map(esc2).join(","))).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `shuyu_export_${Date.now()}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
  toast("已导出 " + rows.length + " 行");
};

$("#btn-png").onclick = () => {
  if (!state.chart) return;
  const url = state.chart.getDataURL({ pixelRatio: 3, backgroundColor: "#FFFFFF" });
  const a = document.createElement("a");
  a.href = url;
  a.download = `shuyu_chart_${Date.now()}.png`;
  a.click();
  toast("图表已保存（3 倍高清）");
};

/* 语音输入 */
(function initVoice() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const btn = $("#btn-mic");
  if (!SR) { btn.style.display = "none"; return; }
  let rec = null;
  btn.onclick = () => {
    if (rec) { rec.stop(); return; }
    rec = new SR();
    rec.lang = "zh-CN";
    rec.interimResults = true;
    rec.onstart = () => btn.classList.add("recording");
    rec.onresult = (e) => {
      let txt = "";
      for (let i = e.resultIndex; i < e.results.length; i++) txt += e.results[i][0].transcript;
      $("#input").value = txt;
    };
    rec.onend = () => { btn.classList.remove("recording"); rec = null; };
    rec.onerror = () => toast("语音识别不可用，请使用键盘输入");
    rec.start();
  };
})();

window.addEventListener("resize", () => state.chart?.resize());
/* ============================================================ 开场动画 */
function initIntro() {
  const el = document.getElementById("intro");
  if (!el) return { step() {}, finish() {} };
  const bar = document.getElementById("intro-bar");
  const pct = document.getElementById("intro-pct");
  const status = document.getElementById("intro-status");
  const cvs = document.getElementById("intro-canvas");

  /* ---------- 粒子聚字 ---------- */
  let parts = [], raf = 0, w = 0, h = 0, dpr = 1;
  let mxs = -999, mys = -999;
  document.addEventListener("mousemove", (e) => { mxs = e.clientX; mys = e.clientY; });
  let phase = "assemble";     // assemble → hold → burst
  let t0 = performance.now();

  function buildTargets() {
    const FS = 210;
    const off = document.createElement("canvas");
    const octx = off.getContext("2d");
    octx.font = `500 ${FS}px "Songti SC", "STSong", serif`;
    const tw = octx.measureText("数语").width;
    off.width = Math.ceil(tw) + 40;
    off.height = Math.ceil(FS * 1.5);
    const c2 = off.getContext("2d");
    c2.font = `500 ${FS}px "Songti SC", "STSong", serif`;
    c2.fillStyle = "#000";
    c2.textAlign = "center";
    c2.textBaseline = "middle";
    c2.fillText("数语", off.width / 2, off.height / 2);

    const data = c2.getImageData(0, 0, off.width, off.height).data;
    const gap = 4;
    const pts = [];
    for (let y = 0; y < off.height; y += gap) {
      for (let x = 0; x < off.width; x += gap) {
        if (data[(y * off.width + x) * 4 + 3] > 128) pts.push([x, y]);
      }
    }
    // 缩放到视口：字宽约占 46vw，最高不超过 34vh
    const cw = off.width, ch = off.height;
    const scale = Math.min((w * 0.46) / cw, (h * 0.34) / ch);
    const cx = w / 2, cy = h * 0.43;
    return pts.map(([x, y]) => ({
      tx: cx + (x - cw / 2) * scale,
      ty: cy + (y - ch / 2) * scale,
    }));
  }

  function initParticles() {
    const targets = buildTargets();
    const n = Math.min(targets.length, 1600);
    parts = targets.slice(0, n).map((t, i) => {
      const a = Math.random() * Math.PI * 2;
      const r = Math.max(w, h) * (0.45 + Math.random() * 0.55);
      return {
        x: w / 2 + Math.cos(a) * r,
        y: h / 2 + Math.sin(a) * r,
        vx: 0, vy: 0,
        tx: t.tx, ty: t.ty,
        d: i * 0.00016,            // 到达错峰
        blue: Math.random() < 0.14,
        s: Math.random() < 0.1 ? 1.7 : 1.2,
        e: 0,                       // 爆散速度
      };
    });
  }

  function resize() {
    if (!cvs) return;
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = cvs.clientWidth; h = cvs.clientHeight;
    cvs.width = w * dpr; cvs.height = h * dpr;
    const ctx = cvs.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    initParticles();
  }

  function frame(now) {
    const ctx = cvs && cvs.getContext("2d");
    if (!ctx) return;
    const el2 = (now - t0) / 1000;
    ctx.clearRect(0, 0, w, h);

    for (const p of parts) {
      if (phase === "assemble") {
        const k = 0.048 + Math.min(0.03, el2 * 0.012);
        const px = (p.tx - p.x), py = (p.ty - p.y);
        p.vx = (p.vx + px * k) * 0.9;
        p.vy = (p.vy + py * k) * 0.9;
        p.x += p.vx; p.y += p.vy;
      } else {
        p.e += 0.55;
        p.x += p.vx * 1.6;
        p.y += p.vy * 1.6;
      }
      // 鼠标排斥：靠近时被推开
      const mdx = p.x - mxs, mdy = p.y - mys;
      const md2 = mdx * mdx + mdy * mdy;
      if (md2 < 12000) {
        const md = Math.sqrt(md2) || 1;
        const f = (1 - md / 110) * 2.4;
        p.vx += (mdx / md) * f;
        p.vy += (mdy / md) * f;
      }
      const dx = p.tx - p.x, dy = p.ty - p.y;
      const near = Math.sqrt(dx * dx + dy * dy) < 6;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.s * (near ? 1 : 1.15), 0, Math.PI * 2);
      ctx.fillStyle = p.blue ? "rgba(26,92,224,.75)" : "rgba(11,13,16,.62)";
      ctx.fill();
    }
    raf = requestAnimationFrame(frame);
  }

  if (cvs) {
    resize();
    window.addEventListener("resize", resize);
    raf = requestAnimationFrame(frame);
  }

  /* ---------- 进度 ---------- */
  let shown = 0, target = 0.1, done = false;
  const label = (v) => (v < 0.32 ? "连接数据仓" : v < 0.64 ? "载入语义层" : v < 0.9 ? "校验安全网关" : "准备界面");

  function reveal() {
    if (done) return;
    done = true;
    phase = "burst";
    if (bar) bar.style.width = "100%";
    if (pct) pct.textContent = "100%";
    if (status) status.textContent = "就绪";
    setTimeout(() => {
      document.body.classList.add("is-ready");
      el.classList.add("lift");
    }, 260);
    setTimeout(() => {
      cancelAnimationFrame(raf);
      el.remove();
    }, 1150);
  }

  function tick() {
    if (done) return;
    shown += (target - shown) * 0.13;
    if (target - shown < 0.002) shown = target;
    const v = Math.round(shown * 100);
    if (bar) bar.style.width = v + "%";
    if (pct) pct.textContent = v + "%";
    if (status) {
      const t = label(shown);
      if (status.textContent !== t) {
        status.style.opacity = "0";
        setTimeout(() => { status.textContent = t; status.style.opacity = "1"; }, 90);
      }
    }
    if (shown >= 0.999) {
      const elapsed = performance.now() - t0;
      const MIN_MS = 1600;
      if (elapsed < MIN_MS) {
        if (!window.__introWait) {
          window.__introWait = setTimeout(reveal, MIN_MS - elapsed);
        }
        requestAnimationFrame(tick);
        return;
      }
      reveal();
      return;
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);

  return { step: (v) => { target = Math.max(target, v); }, finish: reveal };
}

/* ============================================================ 标题逐字入场 */
function splitHeadline() {
  const h1 = document.querySelector(".welcome h1");
  if (!h1 || h1.dataset.split) return;
  h1.dataset.split = "1";
  const html = h1.innerHTML;
  h1.innerHTML = "";
  let i = 0;
  const lines = html.split(/<br\s*\/?>/i);
  lines.forEach((line, li) => {
    const row = document.createElement("span");
    row.className = "hl-row";
    [...line].forEach((ch) => {
      if (ch === " ") { row.appendChild(document.createTextNode(" ")); return; }
      const sp = document.createElement("span");
      sp.className = "ch";
      sp.textContent = ch;
      sp.style.animationDelay = (0.06 + i * 0.038) + "s";
      row.appendChild(sp);
      i++;
    });
    h1.appendChild(row);
    if (li < lines.length - 1) h1.appendChild(document.createElement("br"));
  });
}


/* ============================================================ 命令面板 ⌘K */
function buildCommands() {
  const cmds = [
    { group: "动作", icon: "↻", label: "新对话", desc: "清空当前会话",
      run: () => { state.sessionId = "sess-" + Math.random().toString(36).slice(2, 10); location.reload(); } },
    { group: "动作", icon: "⤓", label: "导出分析报告", desc: "HTML，可直接打印",
      run: () => exportReport() },
    { group: "动作", icon: "⤓", label: "导出 CSV", desc: "当前结果明细",
      run: () => $("#btn-csv").click() },
    { group: "动作", icon: "▦", label: "查看表结构", desc: "字段与中文说明",
      run: () => openSchema() },
  ];
  (state.datasets || []).forEach((d) => cmds.push({
    group: "数据源", icon: (d.name || "?").slice(0, 1), label: "切换到 " + d.name,
    desc: fmt(d.rows) + " 行 · " + d.tables + " 张表",
    run: () => switchDataset(d.id),
  }));
  (state.models || []).forEach((m) => cmds.push({
    group: "模型", icon: "◈", label: "模型：" + m.label, desc: m.desc || m.id,
    run: () => { state.model = m.id; localStorage.setItem("shuyu.model", m.id); renderModels(); toast("已切换到 " + m.label); },
  }));
  (state.efforts || []).forEach((e) => cmds.push({
    group: "推理强度", icon: "▁▄▆", label: "强度：" + e.label, desc: e.desc,
    run: () => { setEffort(e.id); toast("推理强度：" + e.label); },
  }));
  return cmds;
}

let cmdkItems = [];
let cmdkIndex = 0;

function openCmdk() {
  const el = $("#cmdk");
  el.classList.add("show");
  const input = $("#cmdk-input");
  input.value = "";
  renderCmdk("");
  setTimeout(() => input.focus(), 40);
}

function closeCmdk() {
  $("#cmdk").classList.remove("show");
  $("#cmdk-input").blur();
}

function renderCmdk(query) {
  const q = query.trim().toLowerCase();
  const all = buildCommands();
  const scored = all.map((c) => {
    const label = c.label.toLowerCase();
    let score = 9;
    if (!q) score = 0;
    else if (label.startsWith(q)) score = 0;
    else if (label.includes(q)) score = 1;
    else if ((c.desc || "").toLowerCase().includes(q)) score = 2;
    else if (c.group.toLowerCase().includes(q)) score = 3;
    return { c, score };
  }).filter((x) => x.score < 9);
  scored.sort((a, b) => a.score - b.score);   // 稳定排序：同分保持原顺序
  const cmds = scored.map((x) => x.c);

  // 命中标题（score 0/1）时命令优先；否则把「直接提问」放到最前
  const strongHit = scored.some((x) => x.score <= 1);
  const asks = [];
  const raw = query.trim();
  if (raw.length >= 2) {
    const effort = (state.efforts || []).find((e) => e.id === state.effort);
    const effortLabel = effort ? effort.label : "标准";
    asks.push({
      group: "提问", icon: "↩", label: "用「" + effortLabel + "」强度提问：" + raw,
      desc: "直接发送这条问题",
      run: () => { $("#input").value = raw; send(); },
    });
    if (state.effort !== "deep" && state.effort !== "max") {
      asks.push({
        group: "提问", icon: "◕", label: "改用「深度」提问：" + raw,
        desc: "自动切 R1 + 多轮回检",
        run: () => { setEffort("deep"); $("#input").value = raw; send(); },
      });
    }
  }
  cmdkItems = strongHit ? [...cmds, ...asks] : [...asks, ...cmds];
  cmdkIndex = 0;
  const list = $("#cmdk-list");
  list.innerHTML = "";
  let lastGroup = "";
  cmdkItems.forEach((c, i) => {
    if (c.group !== lastGroup) {
      lastGroup = c.group;
      const g = document.createElement("div");
      g.className = "cmdk-group";
      g.textContent = c.group;
      list.appendChild(g);
    }
    const b = document.createElement("button");
    b.className = "cmdk-item" + (i === 0 ? " active" : "");
    b.dataset.i = i;
    b.innerHTML = `<span class="ci">${esc(c.icon)}</span>
      <span class="cl">${esc(c.label)}</span>
      <span class="cd">${esc(c.desc || "")}</span>`;
    b.onmouseenter = () => { cmdkIndex = i; highlightCmdk(); };
    b.onclick = () => runCmdk(i);
    list.appendChild(b);
  });
  if (!cmdkItems.length) {
    list.innerHTML = `<div class="cmdk-group" style="padding:24px 10px;text-align:center">没有匹配的命令</div>`;
  }
}

function highlightCmdk() {
  $$(".cmdk-item").forEach((el, i) => el.classList.toggle("active", i === cmdkIndex));
  const el = $$(".cmdk-item")[cmdkIndex];
  if (el) el.scrollIntoView({ block: "nearest" });
}

function runCmdk(i) {
  const c = cmdkItems[i];
  if (!c) return;
  closeCmdk();
  setTimeout(() => c.run(), 80);
}

function toggleKbd(show) {
  const el = $("#kbd-modal");
  if (!el) return;
  const on = show === undefined ? !el.classList.contains("show") : show;
  el.classList.toggle("show", on);
}
$("#kbd-close").onclick = () => toggleKbd(false);
$("#kbd-modal").onclick = (e) => { if (e.target.id === "kbd-modal") toggleKbd(false); };

document.addEventListener("keydown", (e) => {
  const tag = (e.target.tagName || "").toLowerCase();
  const typing = tag === "input" || tag === "textarea";
  if (e.key === "?" && !typing) { e.preventDefault(); toggleKbd(); return; }
  if (e.key === "Escape") toggleKbd(false);
  const open = $("#cmdk").classList.contains("show");
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    if (open) closeCmdk(); else openCmdk();
    return;
  }
  if (!open) return;
  if (e.key === "Escape") { e.preventDefault(); closeCmdk(); }
  if (e.key === "ArrowDown") { e.preventDefault(); cmdkIndex = Math.min(cmdkIndex + 1, cmdkItems.length - 1); highlightCmdk(); }
  if (e.key === "ArrowUp") { e.preventDefault(); cmdkIndex = Math.max(cmdkIndex - 1, 0); highlightCmdk(); }
  if (e.key === "Enter") { e.preventDefault(); runCmdk(cmdkIndex); }
});
$("#cmdk").onclick = (e) => { if (e.target.id === "cmdk") closeCmdk(); };
$("#cmdk-input").oninput = (e) => renderCmdk(e.target.value);


/* ============================================================ 按需加载重依赖 */
const _loaded = {};
function loadScript(src) {
  if (_loaded[src]) return _loaded[src];
  _loaded[src] = new Promise((resolve, reject) => {
    const el = document.createElement("script");
    el.src = src;
    el.async = true;
    el.onload = resolve;
    el.onerror = () => reject(new Error("加载失败：" + src));
    document.head.appendChild(el);
  });
  return _loaded[src];
}

const THREE_SRC = "/static/three.min.js?v=14";
const ECHARTS_SRC = "/static/echarts.min.js?v=14";

let _echartsReady = null;
function ensureEcharts() {
  if (window.echarts) return Promise.resolve(window.echarts);
  _echartsReady = _echartsReady || loadScript(ECHARTS_SRC).then(() => window.echarts);
  return _echartsReady;
}

/* 首屏渲染完成后再去准备 3D，别和关键路径抢带宽 */
function lazyHero() {
  const idle = window.requestIdleCallback || ((fn) => setTimeout(fn, 600));
  idle(() => {
    loadScript(THREE_SRC).then(() => initHero3D()).catch(() => {});
  }, { timeout: 1800 });
}


/* ============================================================ 分析数据流 */
const stream = (() => {
  const cvs = document.getElementById("stream");
  let raf = 0, ctx = null, w = 0, h = 0, dpr = 1, parts = [], active = false;

  function resize() {
    if (!cvs) return;
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = cvs.clientWidth; h = cvs.clientHeight;
    cvs.width = w * dpr; cvs.height = h * dpr;
    ctx = cvs.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function spawn() {
    const y = h * (0.2 + Math.random() * 0.6);
    parts.push({
      x: -20 - Math.random() * 60, y,
      vx: 1.1 + Math.random() * 1.9,
      amp: 6 + Math.random() * 26,
      ph: Math.random() * Math.PI * 2,
      r: 0.8 + Math.random() * 1.1,
      life: 1,
    });
  }

  function loop() {
    if (!ctx) return;
    ctx.clearRect(0, 0, w, h);
    if (active && Math.random() < 0.22) spawn();
    for (let i = parts.length - 1; i >= 0; i--) {
      const p = parts[i];
      p.x += p.vx;
      p.y += Math.sin(p.x * 0.02 + p.ph) * 0.5;
      p.life -= 0.004;
      if (p.x > w + 30 || p.life <= 0) { parts.splice(i, 1); continue; }
      const a = Math.min(1, p.life) * (0.45 + 0.3 * Math.sin(p.x * 0.02 + p.ph));
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(26,92,224,${a.toFixed(3)})`;
      ctx.fill();
    }
    raf = requestAnimationFrame(loop);
  }

  if (cvs) {
    resize();
    window.addEventListener("resize", resize);
    loop();
  }

  return {
    start() { active = true; cvs && cvs.classList.add("on"); },
    stop() { active = false; setTimeout(() => { if (!active) { parts = []; cvs && cvs.classList.remove("on"); } }, 900); },
  };
})();

/* ============================================================ 历史提问 */
function readHistory() {
  try { return JSON.parse(localStorage.getItem("shuyu.history") || "[]"); } catch (e) { return []; }
}
function pushHistory(q) {
  const list = readHistory().filter((x) => x.q !== q);
  list.unshift({ q, t: Date.now() });
  localStorage.setItem("shuyu.history", JSON.stringify(list.slice(0, 30)));
  renderHistory();
}
function renderHistory() {
  const list = $("#hist-list");
  if (!list) return;
  const items = readHistory();
  if (!items.length) {
    list.innerHTML = '<div class="hist-empty">还没有提问记录</div>';
    return;
  }
  list.innerHTML = items.map((it) => {
    const d = new Date(it.t);
    const hh = String(d.getHours()).padStart(2, "0");
    const mm = String(d.getMinutes()).padStart(2, "0");
    return `<button class="hist-item" data-q="${esc(it.q)}">${esc(it.q)}<small>${d.getMonth() + 1}月${d.getDate()}日 ${hh}:${mm}</small></button>`;
  }).join("");
  list.querySelectorAll(".hist-item").forEach((b) => {
    b.onclick = () => {
      $("#hist-pop").classList.remove("show");
      $("#input").value = b.dataset.q;
      send();
    };
  });
}
function toggleHist(show) {
  const pop = $("#hist-pop");
  const on = show === undefined ? !pop.classList.contains("show") : show;
  pop.classList.toggle("show", on);
  if (on) renderHistory();
}

/* ============================================================ Token 用量监控 */
function fmtTokens(n) {
  n = Number(n) || 0;
  if (n >= 1e8) return (n / 1e8).toFixed(2) + " 亿";
  if (n >= 1e4) return (n / 1e4).toFixed(1) + " 万";
  return n.toLocaleString("zh-CN");
}

function renderUsage(d) {
  const body = $("#usage-body");
  if (!body) return;
  const t = d.totals || {};
  const td = d.today || {};
  const label = $("#usage-label");
  if (label) label.textContent = "Token " + fmtTokens(t.total_tokens || 0);
  const rows = [
    ["今日消耗", fmtTokens(td.total_tokens || 0) + " tokens"],
    ["输入 / 输出", fmtTokens(t.prompt_tokens || 0) + " / " + fmtTokens(t.completion_tokens || 0)],
    ["问答次数", (t.turns || 0) + " 次（模型调用 " + (t.calls || 0) + " 次）"],
    ["平均每条", t.turns ? Math.round((t.total_tokens || 0) / t.turns).toLocaleString("zh-CN") + " tokens" : "—"],
  ];
  const recent = (d.recent || []).slice(0, 8).map((it) => {
    const dd = new Date(it.ts * 1000);
    const hh = String(dd.getHours()).padStart(2, "0");
    const mm = String(dd.getMinutes()).padStart(2, "0");
    return `<div class="usage-item"><b>${fmtTokens(it.total_tokens)}</b>${esc(it.model || "模型调用")}<small>${hh}:${mm} · 输入 ${fmtTokens(it.prompt_tokens)} / 输出 ${fmtTokens(it.completion_tokens)} · ${it.calls || 0} 次调用 · ${it.total_ms || 0} ms</small></div>`;
  }).join("");
  const since = new Date((d.started_at || 0) * 1000);
  const pad = (x) => String(x).padStart(2, "0");
  body.innerHTML = `
    <div class="usage-hero">
      <div class="usage-card"><span>累计 Token</span><b>${fmtTokens(t.total_tokens || 0)}</b></div>
      <div class="usage-card"><span>今日 Token</span><b>${fmtTokens(td.total_tokens || 0)}</b></div>
    </div>
    <div class="usage-rows">${rows.map(([k, v]) => `<div class="usage-row"><span>${k}</span><span>${v}</span></div>`).join("")}</div>
    <div class="usage-recent">${recent || '<div class="usage-empty">还没有用量记录，提一个问题试试</div>'}</div>
    <div class="usage-tip">统计自 ${since.getMonth() + 1}/${since.getDate()} ${pad(since.getHours())}:${pad(since.getMinutes())} 服务启动起；容器重启后清零。</div>
    <a class="usage-link" href="/usage">打开 Token 用量页 →</a>`;
}

async function loadUsage() {
  try {
    const r = await fetch("/api/usage", { cache: "no-store" });
    if (!r.ok) return;
    renderUsage(await r.json());
  } catch (e) { /* 监控面板静默失败，不影响主流程 */ }
}

function toggleUsage(show) {
  const pop = $("#usage-pop");
  if (!pop) return;
  const on = show === undefined ? !pop.classList.contains("show") : show;
  pop.classList.toggle("show", on);
  if (on) loadUsage();
}

$("#btn-usage").onclick = (e) => { e.stopPropagation(); toggleUsage(); };
$("#usage-pop").onclick = (e) => e.stopPropagation();
$("#usage-refresh").onclick = (e) => { e.stopPropagation(); loadUsage(); };
document.addEventListener("click", () => toggleUsage(false));
setTimeout(loadUsage, 1200);
setInterval(() => { if ($("#usage-pop").classList.contains("show")) loadUsage(); }, 20000);

const intro = initIntro();
lazyHero();
const bootPromise = boot();
bootPromise.finally(() => { intro.step(0.78); });
window.addEventListener("load", () => setTimeout(() => intro.step(1), 320));
setTimeout(() => intro.finish(), 2600);          // 兜底：无论如何 2.6s 后收起
document.addEventListener("keydown", () => intro.finish(), { once: true });
document.addEventListener("DOMContentLoaded", splitHeadline);

"use strict";
/* CampusFest Growth Center — client.
   State is saved to the server (SQLite) with a localStorage mirror; every view is
   derived from SOURCE (data.json, rebuilt from the active workbook) + user edits. */

const LOCAL_KEY = "campusfest-growth-center-v4";
const nf = new Intl.NumberFormat("en-IN");
const fmt = n => nf.format(Math.round(Number(n) || 0));
const money = n => (n < 0 ? "−₹" : "₹") + nf.format(Math.abs(Math.round(Number(n) || 0)));
const lakh = n => (n < 0 ? "−₹" : "₹") + (Math.abs(n) / 1e5).toFixed(Math.abs(n) % 1e5 === 0 ? 1 : 2) + "L";
const kmoney = n => Math.abs(n) >= 1e5 ? lakh(n) : (n < 0 ? "−₹" : "₹") + Math.round(Math.abs(n) / 1000) + "k";
const pct = (a, b) => (b ? (100 * a) / b : 0);
const p1 = v => (Number.isFinite(v) ? v.toFixed(1) + "%" : "—");
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const $ = id => document.getElementById(id);
const uid = () => Math.random().toString(36).slice(2, 10);
const today = () => new Date().toISOString().slice(0, 10);

const EDITABLE = ["spend", "identified", "registrations", "confirmed", "attended"];
const DEFAULT_THRESHOLDS = { scaleCpa: 110, scaleShow: 80, stopCpa: 250, stopShow: 65 };
const PRESETS = {
  actual: { label: "2025 mix", budget: 274000, lift: 0, reminder: 0, beta: 0.6, alloc: null },
  base: { label: "Base case", budget: 300000, lift: 2, reminder: 10000, beta: 0.6,
    alloc: { C01: 60000, C02: 50000, C03: 20000, C04: 60000, C05: 40000, C06: 20000, C07: 25000 } },
  stretch: { label: "Stretch", budget: 450000, lift: 4, reminder: 15000, beta: 0.6,
    alloc: { C01: 90000, C02: 70000, C03: 20000, C04: 100000, C05: 70000, C06: 30000, C07: 40000 } },
};
const BETS = [
  { key: "college", ids: ["C04"], name: "College club partnerships", confidence: 0.8,
    concept: "Group registrations through club leads; lowest-CPA scalable channel with 91.7% show-up.", kpi: "Registrations per partner club" },
  { key: "referral", ids: ["C05"], name: "Give-get student referrals", confidence: 0.7,
    concept: "Registrants unlock a priority-entry pass for each friend who checks in; 85.9% show-up.", kpi: "Invites per referrer, invite → check-in" },
  { key: "owned", ids: ["C06", "C07"], name: "Organic search + community groups", confidence: 0.6,
    concept: "SEO event pages and student-community posts; both under ₹100 per attendee.", kpi: "Sessions → registration starts" },
  { key: "amb", ids: ["C01"], name: "Ambassadors in dense college clusters", confidence: 0.7,
    concept: "Recruit ambassadors per cluster instead of per campus; 81.3% show-up at ₹108.", kpi: "Registrations per ambassador per week" },
  { key: "showup", ids: [], name: "24-hour show-up program", confidence: 0.5,
    concept: "Reminder with venue, entry QR and calendar link; tested 1:1 before full roll-out.", kpi: "Show-up rate, treatment vs control" },
];
const CUT = [
  { ids: ["C02"], name: "Paid social → retargeting only", why: "34% of spend for 17% of attendees; show-up 58.6%." },
  { ids: ["C03"], name: "Creator partners → hold at ₹20k", why: "Highest cost per attendee (₹337); show-up 60.3%." },
];

let SOURCE, state, AI = false, saveTimer, toastTimer, taskFilter = "open";
let chat = { threadId: null, messages: [], busy: false, threads: [], memories: [] };

/* ------------------------------------------------------------------ state */
function defaultState() {
  return {
    goalOverrides: {}, overrides: {}, thresholds: { ...DEFAULT_THRESHOLDS }, planned: [], plan: presetPlan("base"),
    gap: { target: null, rate: +(100 * SOURCE.metrics.confirmedAttended / SOURCE.metrics.confirmed).toFixed(1) },
    tasks: [
      { id: uid(), title: "Launch 24-hour show-up test (1:1 randomized)", description: "Randomize confirmed registrants within campaign; treatment gets venue, entry QR and calendar link 24h before doors. Primary KPI: verified check-in rate.", owner: "Arjun Verma", due: "", priority: "High", status: "To do", campaign: "" },
      { id: uid(), title: "Sign 12 new college club partners", description: "Prioritise the five dense private-college clusters; target 25+ registrations per club.", owner: "Meera Iyer", due: "", priority: "High", status: "To do", campaign: "C04" },
      { id: uid(), title: "Cut paid social to retargeting audiences", description: "Pause prospecting ad sets; keep retargeting of page visitors. Stop if cost per attendee stays above ₹200.", owner: "Arjun Verma", due: "", priority: "Medium", status: "To do", campaign: "C02" },
    ],
  };
}
function presetPlan(name) {
  const p = PRESETS[name];
  const alloc = {};
  (SOURCE?.campaigns || []).forEach(c => { alloc[c.id] = p.alloc && p.alloc[c.id] != null ? p.alloc[c.id] : c.spend; });
  return { preset: name, budget: p.budget, lift: p.lift, reminder: p.reminder, beta: p.beta, capacity: 2500, dayShare: dayShare(), alloc };
}
function dayShare() {
  const d = SOURCE?.checkin?.firstEntryByDay || {}; const v = Object.values(d); const t = v.reduce((a, b) => a + b, 0);
  return t ? +(100 * Math.max(...v) / t).toFixed(1) : 70;
}
function normalise(s) {
  const d = defaultState();
  s = s && typeof s === "object" ? s : {};
  const out = { ...d, ...s, goalOverrides: { ...(s.goalOverrides || {}) }, thresholds: { ...d.thresholds, ...(s.thresholds || {}) }, plan: { ...d.plan, ...(s.plan || {}) }, gap: { ...d.gap, ...(s.gap || {}) } };
  out.plan.alloc = { ...d.plan.alloc, ...(s.plan?.alloc || {}) };
  ["tasks", "planned"].forEach(k => { if (!Array.isArray(out[k])) out[k] = d[k]; });
  delete out.goals;
  Object.defineProperty(out, "goals", { enumerable: false, get: () => ({ ...pick(SOURCE.goals), ...out.goalOverrides }) });
  return out;
}
function pick(g) { return { identified: g.identified, registrations: g.registrations, attended: g.attended, budget: g.budget }; }
function save() {
  try { localStorage.setItem(LOCAL_KEY, JSON.stringify(state)); } catch (_) {}
  setSync("saving");
  clearTimeout(saveTimer);
  saveTimer = setTimeout(async () => {
    try {
      const r = await fetch("/api/state", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(state) });
      setSync(r.ok ? "saved" : "offline");
    } catch (_) { setSync("offline"); }
  }, 350);
}
function setSync(mode) {
  const el = $("sync-state"); el.className = "sync " + (mode === "saved" ? "" : mode);
  el.querySelector("span").textContent = mode === "saving" ? "Saving…" : mode === "offline" ? "Saved on this device" : "All changes saved";
}
function commit() { save(); renderAll(); }

/* ------------------------------------------------------------------ derived data */
function campaigns() {
  return SOURCE.campaigns.map(c => {
    const o = state.overrides[c.id] || {};
    const x = { ...c, ...Object.fromEntries(EDITABLE.filter(k => o[k] != null).map(k => [k, Number(o[k])])), owner: o.owner || c.owner, edited: EDITABLE.filter(k => o[k] != null) };
    x.confirmedAttended = o.attended != null || o.confirmed != null ? Math.min(x.attended, x.confirmed) : c.confirmedAttended;
    x.show = pct(x.confirmedAttended, x.confirmed);
    x.cpa = x.attended ? x.spend / x.attended : null;
    x.regRate = pct(x.registrations, x.identified);
    x.decision = decide(x);
    return x;
  });
}
function decide(c) {
  const t = state.thresholds;
  if (!c.attended || c.cpa == null) return "stop";
  const okCpa = c.cpa <= t.scaleCpa, okShow = c.show >= t.scaleShow;
  if (okCpa && okShow) return "scale";
  if (c.cpa >= t.stopCpa || c.show < t.stopShow) return "stop";
  return "change";
}
function totals() {
  const cs = campaigns(), u = SOURCE.unattributed || { identified: 0, attended: 0, confirmed: 0, confirmedAttended: 0, registrations: 0 };
  const sum = k => cs.reduce((n, c) => n + (Number(c[k]) || 0), 0);
  const t = {
    identified: sum("identified") + u.identified, registrations: sum("registrations") + u.registrations,
    confirmed: sum("confirmed") + u.confirmed, attended: sum("attended") + u.attended,
    confirmedAttended: sum("confirmedAttended") + u.confirmedAttended, spend: sum("spend"),
    walkIns: u.attended - u.confirmedAttended + cs.reduce((n, c) => n + Math.max(0, c.attended - c.confirmedAttended), 0),
    reach: sum("reach"), impressions: sum("impressions"), clicks: sum("clicks"), sessions: sum("sessions"), starts: sum("starts"),
    cancelled: sum("cancelled"), waitlisted: sum("waitlisted"), interested: sum("interested"),
  };
  t.show = pct(t.confirmedAttended, t.confirmed);
  t.cpa = t.attended ? t.spend / t.attended : 0;
  t.noShow = Math.max(0, t.confirmed - t.confirmedAttended);
  t.notConfirmed = Math.max(0, t.registrations - t.confirmed);
  t.unregistered = Math.max(0, t.identified - u.identified - t.registrations);
  return t;
}
function wilson(k, n, z = 1.96) {
  if (!n) return [0, 0];
  const p = k / n, d = 1 + z * z / n, c = (p + z * z / (2 * n)) / d, h = (z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d;
  return [100 * (c - h), 100 * (c + h)];
}
function planModel(plan = state.plan) {
  const cs = campaigns(), beta = Number(plan.beta) || 0.6, lift = (Number(plan.lift) || 0) / 100;
  const rows = cs.map(c => {
    const s = Math.max(0, Number(plan.alloc[c.id] ?? c.spend) || 0);
    const m = c.spend > 0 ? (s > 0 ? Math.pow(s / c.spend, beta) : 0) : 0;
    const conf = c.confirmed * m, baseShow = c.confirmed ? c.confirmedAttended / c.confirmed : 0;
    const showNew = Math.min(1, baseShow + lift);
    const channelAtt = conf * baseShow + Math.max(0, c.attended - c.confirmedAttended) * m;
    const liftAtt = conf * (showNew - baseShow);
    return { id: c.id, name: c.name, base: c.attended, baseSpend: c.spend, spend: s, identified: c.identified * m, registrations: c.registrations * m,
      confirmed: conf, channelAtt, liftAtt, attended: channelAtt + liftAtt, reach: c.reach * m, sessions: c.sessions * m, starts: c.starts * m };
  });
  const u = SOURCE.unattributed || { attended: 0, identified: 0 };
  const sum = k => rows.reduce((n, r) => n + r[k], 0);
  const uncapped = sum("attended") + u.attended;
  const share = (Number(plan.dayShare) || 70) / 100, cap = Number(plan.capacity) || 0;
  const peak = uncapped * share;
  const attended = cap && peak > cap ? cap / share : uncapped;
  const spend = sum("spend") + (Number(plan.reminder) || 0);
  return { rows, uncapped, attended, peak: attended * share, capped: cap && peak > cap, cap, share, spend, budget: Number(plan.budget) || 0,
    identified: sum("identified") + u.identified, registrations: sum("registrations"), confirmed: sum("confirmed"), liftAtt: sum("liftAtt"),
    reach: sum("reach"), sessions: sum("sessions"), starts: sum("starts"), cpa: attended ? spend / attended : 0 };
}
function betRows(pm = planModel()) {
  const by = Object.fromEntries(pm.rows.map(r => [r.id, r]));
  const sum = (ids, f) => ids.reduce((n, id) => n + (by[id] ? f(by[id]) : 0), 0);
  const bets = BETS.map(b => {
    const inc = b.key === "showup" ? pm.liftAtt : sum(b.ids, r => r.channelAtt - r.base);
    const extra = b.key === "showup" ? Number(state.plan.reminder) || 0 : sum(b.ids, r => r.spend - r.baseSpend);
    const score = extra > 0 ? (inc / (extra / 1000)) * b.confidence : inc > 0 ? 99 : 0;
    return { ...b, inc, extra, spend: b.key === "showup" ? extra : sum(b.ids, r => r.spend), score };
  }).sort((a, b) => b.score - a.score);
  const cut = CUT.map(c => ({ ...c, inc: sum(c.ids, r => r.channelAtt - r.base), extra: sum(c.ids, r => r.spend - r.baseSpend), spend: sum(c.ids, r => r.spend) }));
  return { bets, cut };
}

/* ------------------------------------------------------------------ boot */
async function boot() {
  bindStatic();
  await loadSource();
  let saved = null;
  try { const r = await fetch("/api/state"); if (r.ok) saved = (await r.json()).state; setSync("saved"); } catch (_) { setSync("offline"); }
  if (!saved) { try { saved = JSON.parse(localStorage.getItem(LOCAL_KEY) || "null"); } catch (_) {} }
  state = normalise(saved);
  try { AI = (await (await fetch("/api/status")).json()).ai; } catch (_) { AI = false; }
  renderAll();
  loadThreads(); loadMemories();
  const page = location.hash.slice(1); if (page && $("page-" + page)) navigate(page);
}
async function loadSource() {
  SOURCE = await (await fetch("data.json", { cache: "no-store" })).json();
  try { const d = await (await fetch("/api/dataset")).json(); SOURCE.source.file = d.file; SOURCE.source.custom = d.custom; SOURCE.source.updated = d.updated; } catch (_) {}
}
function bindStatic() {
  document.addEventListener("click", e => {
    const nav = e.target.closest("[data-page]");
    if (nav) { navigate(nav.dataset.page); return; }
  });
  $("export-button").onclick = exportCsv;
  $("reset-overrides").onclick = () => { if (confirm("Restore every campaign value to the workbook figures?")) { state.overrides = {}; commit(); toast("Campaign values restored"); } };
  $("add-campaign").onclick = () => plannedModal();
  $("add-task").onclick = () => taskModal();
  $("edit-goals").onclick = goalsModal;
  $("plan-presets").onclick = e => { const b = e.target.closest("button[data-preset]"); if (b) { state.plan = presetPlan(b.dataset.preset); commit(); } };
  $("task-filter").onclick = e => { const b = e.target.closest("button"); if (b) { taskFilter = b.dataset.filter; renderTasks(); } };
  $("task-owner-filter").onchange = renderTasks;
  $("upload").onchange = uploadWorkbook;
  $("reset-dataset").onclick = resetWorkbook;
  $("new-chat").onclick = newChat;
  $("chat-form").onsubmit = e => { e.preventDefault(); sendChat(); };
  const input = $("chat-input");
  input.addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendChat(); } });
  input.addEventListener("input", () => { input.style.height = "auto"; input.style.height = Math.min(140, input.scrollHeight) + "px"; });
  $("chips").onclick = e => { const b = e.target.closest("button[data-q]"); if (b) { input.value = b.dataset.q; sendChat(); } };
  window.addEventListener("hashchange", () => { const p = location.hash.slice(1); if ($("page-" + p)) navigate(p, true); });
}
function navigate(page, fromHash) {
  document.querySelectorAll(".page").forEach(p => p.classList.toggle("active", p.id === "page-" + page));
  document.querySelectorAll(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.page === page));
  const titles = { overview: "Overview", campaigns: "Campaigns", plan: "Plan & bets", work: "Work queue", analyst: "Growth Analyst", data: "Data" };
  $("crumb-page").textContent = titles[page] || "Overview";
  if (!fromHash) history.replaceState(null, "", "#" + page);
  if (page === "analyst") { renderChat(); setTimeout(() => $("chat-input").focus(), 50); } else window.scrollTo(0, 0);
}

/* ------------------------------------------------------------------ render */
function renderAll() {
  const ev = SOURCE.event;
  $("side-event").textContent = ev.name; $("side-dates").textContent = "Bengaluru · " + ev.dates;
  $("source-pill").textContent = SOURCE.source.file; $("source-pill").title = "Active workbook";
  renderOverview(); renderCampaigns(); renderPlan(); renderTasks(); renderData();
}

function kpi(label, value, foot, progress, cls = "") {
  const bar = progress == null ? "" : `<div class="bar ${cls}"><i style="width:${Math.max(0, Math.min(100, progress))}%"></i></div>`;
  return `<div class="kpi"><div class="label">${label}</div><div class="value num">${value}</div>${bar}<div class="foot">${foot}</div></div>`;
}
function goalClass(v) { return v >= 100 ? "" : v >= 90 ? "warn" : "bad"; }

function renderOverview() {
  const t = totals(), g = state.goals, ev = SOURCE.event;
  $("overview-sub").textContent = `${ev.name} · ${ev.dates} · Bengaluru · goal set “${SOURCE.goals.version}”`;
  const ga = pct(t.attended, g.attended), gr = pct(t.registrations, g.registrations), gb = pct(t.spend, g.budget);
  const [lo, hi] = wilson(t.confirmedAttended, t.confirmed);
  $("kpis").innerHTML = [
    kpi("Verified attendees", fmt(t.attended), `<span>${ga.toFixed(1)}% of ${fmt(g.attended)}</span><span class="${ga >= 100 ? "good" : "bad"}">${ga >= 100 ? "+" : "−"}${fmt(Math.abs(g.attended - t.attended))}</span>`, ga, goalClass(ga)),
    kpi("Registrations", fmt(t.registrations), `<span>${gr.toFixed(1)}% of ${fmt(g.registrations)}</span><span class="${gr >= 100 ? "good" : "bad"}">${gr >= 100 ? "+" : "−"}${fmt(Math.abs(g.registrations - t.registrations))}</span>`, gr, goalClass(gr)),
    kpi("Show-up rate", p1(t.show), `<span>${fmt(t.confirmedAttended)} of ${fmt(t.confirmed)} confirmed</span><span>${lo.toFixed(1)}–${hi.toFixed(1)}%</span>`),
    kpi("Marketing spend", lakh(t.spend), `<span>${gb.toFixed(1)}% of ${lakh(g.budget)}</span><span>${money(g.budget - t.spend)} left</span>`, gb, gb > 100 ? "bad" : ""),
    kpi("Cost per attendee", money(t.cpa), `<span>${money(t.spend)} ÷ ${fmt(t.attended)}</span><span>blended</span>`),
  ].join("");

  const steps = [
    { name: "Identified", sub: "external people", n: t.identified, goal: g.identified },
    { name: "Registered", sub: p1(pct(t.registrations, t.identified - (SOURCE.unattributed?.identified || 0))) + " of leads", n: t.registrations, goal: g.registrations },
    { name: "Confirmed", sub: p1(pct(t.confirmed, t.registrations)) + " of registered", n: t.confirmed },
    { name: "Attended", sub: `${fmt(t.confirmedAttended)} confirmed + ${fmt(t.walkIns)} walk-in`, n: t.attended, goal: g.attended, split: t.confirmedAttended },
  ];
  const max = Math.max(...steps.map(s => Math.max(s.n, s.goal || 0)), 1);
  $("funnel").innerHTML = steps.map(s => `<div class="f-row"><div class="f-name">${s.name}<small>${s.sub}</small></div>
    <div class="f-track">${s.split != null ? `<div class="f-fill walk" style="width:${pct(s.n, max)}%"></div><div class="f-fill" style="width:${pct(s.split, max)}%"></div>` : `<div class="f-fill" style="width:${pct(s.n, max)}%"></div>`}
    ${s.goal ? `<div class="f-goal" style="left:${pct(s.goal, max)}%" title="Goal ${fmt(s.goal)}"></div>` : ""}</div>
    <div class="f-val num">${fmt(s.n)}<small>${s.goal ? pct(s.n, s.goal).toFixed(0) + "% of goal " + fmt(s.goal) : "&nbsp;"}</small></div></div>`).join("");

  const tf = [
    ["Impressions", t.impressions, ""], ["Clicks", t.clicks, p1(pct(t.clicks, t.impressions)) + " CTR"],
    ["Page sessions", t.sessions, p1(pct(t.sessions, t.clicks)) + " of clicks"], ["Registration starts", t.starts, p1(pct(t.starts, t.sessions)) + " of sessions"],
    ["Registrations", t.registrations, p1(pct(t.registrations, t.starts)) + " of starts"],
  ];
  $("top-funnel").innerHTML = tf.map(([k, v, s]) => `<div class="tf"><span>${k}</span><strong class="num">${fmt(v)}</strong><small>${s || "&nbsp;"}</small></div>`).join("");

  const leaks = [
    { n: t.noShow, title: "Confirmed but did not attend", text: `${p1(100 - t.show)} of confirmed registrants never checked in. Lowest show-up: ${lowTwo()}.` },
    { n: t.unregistered, title: "Leads who never registered", text: `${p1(pct(t.unregistered, t.identified - (SOURCE.unattributed?.identified || 0)))} of campaign-identified people stopped before registering.` },
    { n: t.notConfirmed, title: "Registered, not confirmed", text: `${fmt(t.cancelled)} cancelled · ${fmt(t.waitlisted)} waitlisted · ${fmt(t.interested)} still interested.` },
  ].sort((a, b) => b.n - a.n);
  $("leaks").innerHTML = leaks.map((l, i) => `<div class="leak ${i ? "" : "first"}"><div class="leak-top"><span>${l.title}</span><strong class="num">${fmt(l.n)}</strong></div><p>${l.text}</p></div>`).join("");

  const wk = SOURCE.weekly, labels = wk.map(w => shortDate(w.date));
  lineChart($("pace-chart"), labels, [
    { name: "Registrations", color: "var(--green)", values: wk.map(w => w.registrations) },
    { name: "Confirmed", color: "var(--blue)", values: wk.map(w => w.confirmed) },
    { name: "Registration goal", color: "#16201c", dash: true, step: true, values: wk.map(w => w.goalRegistrations) },
  ], fmt, $("pace-legend"));
  lineChart($("spend-chart"), labels, [
    { name: "Net spend", color: "var(--orange)", values: wk.map(w => w.spend) },
    { name: "Budget", color: "#16201c", dash: true, step: true, values: wk.map(w => w.budget) },
  ], v => "₹" + (v / 1000).toFixed(0) + "k", $("spend-legend"));

  const cs = campaigns();
  $("overview-table").innerHTML = `<thead><tr><th>Campaign</th><th>Spend</th><th>Registrations</th><th>Attendees</th><th>Show-up</th><th>Cost / attendee</th><th>Share of spend</th><th>Share of attendees</th><th class="l">Call</th></tr></thead><tbody>` +
    cs.slice().sort((a, b) => (a.cpa ?? 1e9) - (b.cpa ?? 1e9)).map(c => `<tr><td class="name"><strong>${esc(c.name)}</strong><small>${esc(c.owner)}</small></td><td class="num">${money(c.spend)}</td><td class="num">${fmt(c.registrations)}</td><td class="num">${fmt(c.attended)}</td><td class="num">${p1(c.show)}</td><td class="num">${c.cpa == null ? "—" : money(c.cpa)}</td><td class="num">${p1(pct(c.spend, t.spend))}</td><td class="num">${p1(pct(c.attended, t.attended))}</td><td class="l">${tag(c.decision)}</td></tr>`).join("") + "</tbody>";

  renderSignals(t, cs);
  const open = state.tasks.filter(x => x.status !== "Done").sort(taskSort).slice(0, 4);
  $("next-tasks").innerHTML = open.length ? open.map(taskLine).join("") : `<div class="empty">No open actions.</div>`;
  bindTaskChecks($("next-tasks"));
}
function lowTwo() { return campaigns().filter(c => c.confirmed).sort((a, b) => a.show - b.show).slice(0, 2).map(c => `${esc(c.name)} ${p1(c.show)}`).join(", "); }
function renderSignals(t, cs) {
  const g = state.goals, sorted = cs.filter(c => c.cpa != null).sort((a, b) => a.cpa - b.cpa);
  const best = sorted[0], worst = sorted[sorted.length - 1];
  const lowShow = cs.slice().sort((a, b) => a.show - b.show)[0];
  const gap = g.attended - t.attended, need = Math.ceil(Math.max(0, gap) / ((t.show || 77) / 100));
  const items = [
    [gap > 0 ? "var(--red)" : "var(--green)", gap > 0 ? `<b>${fmt(gap)} attendees short</b> of the ${fmt(g.attended)} goal — about ${fmt(need)} more confirmations at the current ${p1(t.show)} show-up.` : `<b>Goal met</b> with ${fmt(-gap)} attendees to spare.`],
    ["var(--orange)", `<b>${fmt(t.noShow)} confirmed no-shows</b> — people who already said yes. ${esc(lowShow.name)} shows up at only ${p1(lowShow.show)} vs ${p1(t.show)} overall.`],
    ["var(--green)", `<b>${esc(best.name)}</b> delivers attendees at ${money(best.cpa)} — ${(worst.cpa / best.cpa).toFixed(1)}× cheaper than ${esc(worst.name)} (${money(worst.cpa)}).`],
    ["var(--blue)", `<b>${money(g.budget - t.spend)} of budget unspent</b> (${p1(pct(t.spend, g.budget))} used). Registrations reached ${p1(pct(t.registrations, g.registrations))} of goal.`],
  ];
  $("signals").innerHTML = items.map(([c, h]) => `<div class="signal"><span class="dot" style="background:${c}"></span><div>${h}</div></div>`).join("");
}
function tag(d) { return `<span class="tag ${d}">${{ scale: "Scale", change: "Change", stop: "Stop", plan: "Planned" }[d]}</span>`; }
function shortDate(d) { const x = new Date(d + "T00:00:00"); return x.toLocaleDateString("en-IN", { day: "numeric", month: "short" }); }

/* ---- campaigns page */
function renderCampaigns() {
  const cs = campaigns(), t = totals(), th = state.thresholds;
  $("nav-campaigns").textContent = cs.length + state.planned.length;
  const counts = { scale: 0, change: 0, stop: 0 }; cs.forEach(c => counts[c.decision]++);
  $("campaign-kpis").innerHTML = [
    kpi("Live campaigns", cs.length, `<span>${state.planned.length} planned</span>`),
    kpi("Scale / change / stop", `${counts.scale} · ${counts.change} · ${counts.stop}`, `<span>against current thresholds</span>`),
    kpi("Blended cost / attendee", money(t.cpa), `<span>${lakh(t.spend)} spend</span>`),
    kpi("Show-up rate", p1(t.show), `<span>${fmt(t.noShow)} confirmed no-shows</span>`),
  ].join("");
  const cell = (c, k) => `<input class="cell-input num ${c.edited.includes(k) ? "edited" : ""}" data-id="${c.id}" data-k="${k}" type="number" min="0" step="1" value="${Math.round(c[k])}">`;
  $("campaign-table").innerHTML = `<thead><tr><th>Campaign</th><th class="l">Owner</th><th>Spend ₹</th><th>Identified</th><th>Registered</th><th>Confirmed</th><th>Attended</th><th>Reg. rate</th><th>Show-up (95% CI)</th><th>Cost / attendee</th><th class="l">Call</th></tr></thead><tbody>` +
    cs.map(c => { const [lo, hi] = wilson(c.confirmedAttended, c.confirmed); return `<tr><td class="name"><strong>${esc(c.name)}</strong><small>${c.id} · ${esc(c.channel)}</small></td>
    <td class="l"><input class="cell-input" style="width:120px;text-align:left" data-id="${c.id}" data-k="owner" value="${esc(c.owner)}"></td>
    <td>${cell(c, "spend")}</td><td>${cell(c, "identified")}</td><td>${cell(c, "registrations")}</td><td>${cell(c, "confirmed")}</td><td>${cell(c, "attended")}</td>
    <td class="num">${p1(c.regRate)}</td><td class="num">${p1(c.show)} <small style="color:var(--muted)">${lo.toFixed(0)}–${hi.toFixed(0)}</small></td><td class="num">${c.cpa == null ? "—" : money(c.cpa)}</td><td class="l">${tag(c.decision)}</td></tr>`; }).join("") +
    `</tbody><tfoot><tr><td>Total incl. ${fmt(SOURCE.unattributed?.attended || 0)} walk-ins</td><td></td><td class="num">${money(t.spend)}</td><td class="num">${fmt(t.identified)}</td><td class="num">${fmt(t.registrations)}</td><td class="num">${fmt(t.confirmed)}</td><td class="num">${fmt(t.attended)}</td><td></td><td class="num">${p1(t.show)}</td><td class="num">${money(t.cpa)}</td><td></td></tr></tfoot>`;
  $("campaign-table").querySelectorAll("input").forEach(inp => inp.onchange = () => {
    const id = inp.dataset.id, k = inp.dataset.k, src = SOURCE.campaigns.find(c => c.id === id);
    const o = state.overrides[id] = state.overrides[id] || {};
    if (k === "owner") { const v = inp.value.trim(); if (v && v !== src.owner) o.owner = v; else delete o.owner; }
    else { const v = Math.max(0, Math.round(Number(inp.value))); if (!Number.isFinite(v)) return; if (v === src[k]) delete o[k]; else o[k] = v; }
    if (!Object.keys(o).length) delete state.overrides[id];
    commit(); toast("Updated — all views recalculated");
  });
  barChart($("cpa-chart"), cs.filter(c => c.cpa != null).sort((a, b) => a.cpa - b.cpa), t.cpa);
  $("thresholds").innerHTML = `
    <div class="th-box"><h3>${tag("scale")}</h3><label>Cost / attendee ≤ ₹<input type="number" data-t="scaleCpa" value="${th.scaleCpa}"></label><label>Show-up ≥ %<input type="number" data-t="scaleShow" value="${th.scaleShow}"></label></div>
    <div class="th-box"><h3>${tag("stop")}</h3><label>Cost / attendee ≥ ₹<input type="number" data-t="stopCpa" value="${th.stopCpa}"></label><label>Show-up &lt; %<input type="number" data-t="stopShow" value="${th.stopShow}"></label></div>
    <div class="th-note">Scale when both scale tests pass; stop when either stop test trips; everything else is <b>Change</b>. Defaults: scale ≈ 20% below the ${money(t.cpa)} blended cost; stop ≈ 2× blended or 12 points below the ${p1(t.show)} show-up.</div>`;
  $("thresholds").querySelectorAll("input").forEach(inp => inp.onchange = () => { const v = Number(inp.value); if (Number.isFinite(v)) { state.thresholds[inp.dataset.t] = v; commit(); } });
  renderPlanned();
}
function renderPlanned() {
  const el = $("planned-list");
  if (!state.planned.length) { el.innerHTML = `<div class="empty">No planned campaigns yet. Use “+ New campaign”.</div>`; return; }
  el.innerHTML = state.planned.map(p => `<div class="planned"><div><strong>${esc(p.name)}</strong><small>${esc(p.channel || "")}${p.notes ? " · " + esc(p.notes) : ""}</small></div>
    <div>${esc(p.owner)}<small>owner</small></div><div>${esc(p.start || "—")} → ${esc(p.end || "—")}<small>dates</small></div>
    <div class="num">${money(p.budget)} · ${fmt(p.expected)}<small>budget · expected attendees${p.expected ? " · " + money(p.budget / p.expected) + "/att." : ""}</small></div>
    <div>${tag("plan")}</div><div style="text-align:right"><button class="icon-btn" data-edit="${p.id}" title="Edit">✎</button><button class="icon-btn" data-del="${p.id}" title="Delete">✕</button></div></div>`).join("");
  el.querySelectorAll("[data-edit]").forEach(b => b.onclick = () => plannedModal(state.planned.find(p => p.id === b.dataset.edit)));
  el.querySelectorAll("[data-del]").forEach(b => b.onclick = () => { if (confirm("Delete this planned campaign?")) { state.planned = state.planned.filter(p => p.id !== b.dataset.del); commit(); } });
}

/* ---- plan page */
function renderPlan() {
  const pl = state.plan, pm = planModel(), g = state.goals;
  document.querySelectorAll("#plan-presets button").forEach(b => b.classList.toggle("on", b.dataset.preset === pl.preset));
  const over = pm.spend - pm.budget;
  $("plan-kpis").innerHTML = [
    kpi("Projected attendees", fmt(pm.attended), `<span>${pct(pm.attended, g.attended).toFixed(0)}% of ${fmt(g.attended)} goal</span><span class="${pm.attended >= SOURCE.metrics.attended ? "good" : "bad"}">${pm.attended >= SOURCE.metrics.attended ? "+" : "−"}${fmt(Math.abs(pm.attended - SOURCE.metrics.attended))} vs 2025</span>`),
    kpi("Plan spend", lakh(pm.spend), `<span>of ${lakh(pm.budget)} budget</span><span class="${over > 0 ? "bad" : "good"}">${over > 0 ? money(over) + " over" : money(-over) + " reserve"}</span>`, pct(pm.spend, pm.budget), over > 0 ? "bad" : ""),
    kpi("Cost per attendee", money(pm.cpa), `<span>${money(Math.max(pm.spend, pm.budget) / pm.attended)} on full budget</span><span>2025: ${money(SOURCE.metrics.marketingSpend / SOURCE.metrics.attended)}</span>`),
    kpi("Projected confirmations", fmt(pm.confirmed), `<span>${fmt(pm.registrations)} registrations</span>`),
    kpi("Peak-day load", fmt(pm.peak), `<span>${pm.cap ? `${pct(pm.peak, pm.cap).toFixed(0)}% of ${fmt(pm.cap)}/day` : "no capacity set"}</span>${pm.capped ? `<span class="bad">capped</span>` : ""}`, pm.cap ? pct(pm.peak, pm.cap) : null, pm.cap && pct(pm.peak, pm.cap) > 95 ? "bad" : ""),
  ].join("");
  $("plan-table").innerHTML = `<thead><tr><th>Channel</th><th>2025 spend</th><th>Plan spend ₹</th><th>2025 attendees</th><th>Projected</th><th>Change</th><th>Cost / attendee</th><th>Marginal ₹ / extra</th></tr></thead><tbody>` +
    pm.rows.map(r => { const d = r.attended - r.base, ds = r.spend - r.baseSpend; return `<tr><td class="name"><strong>${esc(r.name)}</strong></td><td class="num">${money(r.baseSpend)}</td>
      <td><input class="cell-input num" data-plan="${r.id}" type="number" min="0" step="1000" value="${r.spend}"></td><td class="num">${fmt(r.base)}</td><td class="num">${fmt(r.attended)}</td>
      <td class="num ${d >= 0 ? "good" : "bad"}">${d >= 0 ? "+" : "−"}${fmt(Math.abs(d))}</td><td class="num">${r.attended ? money(r.spend / r.attended) : "—"}</td><td class="num">${ds > 0 && d > 0 ? money(ds / d) : "—"}</td></tr>`; }).join("") +
    `<tr><td class="name"><strong>Show-up program</strong><small>reminders · entry QR · calendar</small></td><td class="num">₹0</td><td><input class="cell-input num" data-plan="reminder" type="number" min="0" step="1000" value="${pl.reminder}"></td><td class="num">—</td><td class="num">${fmt(pm.liftAtt)}</td><td class="num good">+${fmt(pm.liftAtt)}</td><td class="num">${pm.liftAtt ? money(pl.reminder / pm.liftAtt) : "—"}</td><td></td></tr>` +
    `</tbody><tfoot><tr><td>Total incl. ${fmt(SOURCE.unattributed?.attended || 0)} walk-ins</td><td class="num">${money(SOURCE.metrics.marketingSpend)}</td><td class="num">${money(pm.spend)}</td><td class="num">${fmt(SOURCE.metrics.attended)}</td><td class="num">${fmt(pm.attended)}</td><td class="num">+${fmt(pm.attended - SOURCE.metrics.attended)}</td><td class="num">${money(pm.cpa)}</td><td></td></tr></tfoot>`;
  $("plan-table").querySelectorAll("input").forEach(inp => inp.onchange = () => {
    const v = Math.max(0, Math.round(Number(inp.value) || 0));
    if (inp.dataset.plan === "reminder") state.plan.reminder = v; else state.plan.alloc[inp.dataset.plan] = v;
    state.plan.preset = "custom"; commit();
  });
  const fields = [
    ["budget", "Marketing budget (₹)", 1000], ["lift", "Show-up lift from program (pts)", 0.5], ["beta", "Scale efficiency β (0–1)", 0.05],
    ["capacity", "Venue capacity per day", 100], ["dayShare", "Peak-day share of attendees (%)", 1],
  ];
  $("plan-inputs").innerHTML = fields.map(([k, l, s]) => `<label>${l}<input type="number" step="${s}" data-in="${k}" value="${pl[k]}"></label>`).join("");
  $("plan-inputs").querySelectorAll("input").forEach(inp => inp.onchange = () => { const v = Number(inp.value); if (Number.isFinite(v)) { state.plan[inp.dataset.in] = inp.dataset.in === "beta" ? Math.max(0.05, Math.min(1, v)) : Math.max(0, v); state.plan.preset = "custom"; commit(); } });
  $("plan-funnel").innerHTML = [
    ["Reach (summed daily)", pm.reach], ["Landing sessions", pm.sessions], ["Registration starts", pm.starts], ["Identified people", pm.identified],
    ["Registrations", pm.registrations], ["Confirmed", pm.confirmed], ["Verified attendees", pm.attended],
  ].map(([k, v]) => `<div class="pf"><span>${k}</span><b class="num">${fmt(v)}</b></div>`).join("");

  const { bets, cut } = betRows(pm);
  $("bets").innerHTML = bets.map((b, i) => `<div class="bet"><span class="rank">${i + 1}</span><div><h3>${esc(b.name)}</h3><p>${esc(b.concept)}</p></div>
    <div class="metric"><strong class="${b.inc >= 0 ? "good" : "bad"}">${b.inc >= 0 ? "+" : "−"}${fmt(Math.abs(b.inc))}</strong><small>attendees</small></div>
    <div class="metric"><strong>${b.extra >= 0 ? "+" : "−"}${kmoney(Math.abs(b.extra))}</strong><small>extra spend</small></div>
    <p><b>Confidence ${Math.round(b.confidence * 100)}%</b> · KPI: ${esc(b.kpi)}</p></div>`).join("") +
    cut.map(c => `<div class="bet cut"><span class="rank">✕</span><div><h3>${esc(c.name)}</h3><p>${esc(c.why)}</p></div>
    <div class="metric"><strong class="bad">${c.inc >= 0 ? "+" : "−"}${fmt(Math.abs(c.inc))}</strong><small>attendees</small></div>
    <div class="metric"><strong>${c.extra >= 0 ? "+" : "−"}${kmoney(Math.abs(c.extra))}</strong><small>spend freed</small></div>
    <p>Deprioritised — budget moves to the ranked bets.</p></div>`).join("");

  const gp = { ...state.gap, target: state.gap.target ?? state.goals.attended }, t = totals(), need = Math.max(0, gp.target - t.attended), conf = gp.rate > 0 ? Math.ceil(need / (gp.rate / 100)) : 0;
  $("gap").innerHTML = `<label>Attendee target<input type="number" data-gap="target" value="${gp.target}"></label><label>Show-up rate (%)<input type="number" step="0.1" data-gap="rate" value="${gp.rate}"></label>
    <div class="out"><strong>${need ? fmt(conf) + " more confirmations" : "Target already met"}</strong><p>${need ? `${fmt(need)} attendees short of ${fmt(gp.target)}; ⌈${fmt(need)} ÷ ${gp.rate}%⌉ = ${fmt(conf)}. At ${money(t.cpa)} per attendee that is about ${money(need * t.cpa)} of spend at the blended rate.` : `${fmt(t.attended)} verified attendees ≥ ${fmt(gp.target)}.`}</p></div>`;
  $("gap").querySelectorAll("input").forEach(inp => inp.onchange = () => { const v = Number(inp.value); if (Number.isFinite(v) && v >= 0) { state.gap[inp.dataset.gap] = v; commit(); } });
}

/* ---- work queue */
function taskSort(a, b) { const p = { High: 0, Medium: 1, Low: 2 }; return (p[a.priority] - p[b.priority]) || String(a.due || "9").localeCompare(String(b.due || "9")); }
function taskLine(x) {
  const late = x.due && x.status !== "Done" && x.due < today();
  return `<div class="next"><button class="check ${x.status === "Done" ? "on" : ""}" data-check="${x.id}" aria-label="Toggle done">✓</button><div class="t"><strong>${esc(x.title)}</strong><small>${esc(x.owner)} · <span class="${late ? "overdue" : ""}">${x.due ? "due " + esc(x.due) : "no date"}</span></small></div><span class="prio ${x.priority}">${x.priority}</span></div>`;
}
function bindTaskChecks(root) {
  root.querySelectorAll("[data-check]").forEach(b => b.onclick = () => { const x = state.tasks.find(t => t.id === b.dataset.check); x.status = x.status === "Done" ? "To do" : "Done"; commit(); });
}
function renderTasks() {
  const all = state.tasks, open = all.filter(x => x.status !== "Done");
  $("nav-tasks").textContent = open.length || "";
  const late = open.filter(x => x.due && x.due < today()).length;
  $("task-kpis").innerHTML = [
    kpi("Open", open.length, `<span>${all.length - open.length} done</span>`),
    kpi("High priority", open.filter(x => x.priority === "High").length, `<span>open</span>`),
    kpi("Overdue", late, `<span class="${late ? "bad" : ""}">${late ? "needs attention" : "on track"}</span>`),
    kpi("In progress", all.filter(x => x.status === "In progress").length, `<span>owners: ${new Set(open.map(x => x.owner)).size}</span>`),
  ].join("");
  document.querySelectorAll("#task-filter button").forEach(b => b.classList.toggle("on", b.dataset.filter === taskFilter));
  const sel = $("task-owner-filter"), cur = sel.value, owners = [...new Set(all.map(x => x.owner).filter(Boolean))].sort();
  sel.innerHTML = `<option value="">All owners</option>` + owners.map(o => `<option ${o === cur ? "selected" : ""}>${esc(o)}</option>`).join("");
  const rows = all.filter(x => (taskFilter === "all" || (taskFilter === "done" ? x.status === "Done" : x.status !== "Done")) && (!sel.value || x.owner === sel.value)).sort(taskSort);
  const cname = id => SOURCE.campaigns.find(c => c.id === id)?.name || "";
  $("task-table").innerHTML = `<thead><tr><th class="l">Task</th><th class="l">Campaign</th><th class="l">Owner</th><th class="l">Due</th><th class="l">Priority</th><th class="l">Status</th><th></th></tr></thead><tbody>` +
    (rows.length ? rows.map(x => { const late = x.due && x.status !== "Done" && x.due < today(); return `<tr><td class="l name" style="white-space:normal;max-width:420px"><strong>${esc(x.title)}</strong><small>${esc(x.description || "")}</small></td>
      <td class="l">${esc(cname(x.campaign)) || "—"}</td><td class="l">${esc(x.owner)}</td><td class="l ${late ? "overdue" : ""}">${esc(x.due || "—")}</td><td class="l"><span class="prio ${x.priority}">${x.priority}</span></td>
      <td class="l"><select class="status-sel" data-status="${x.id}">${["To do", "In progress", "Blocked", "Done"].map(s => `<option ${s === x.status ? "selected" : ""}>${s}</option>`).join("")}</select></td>
      <td><button class="icon-btn" data-edit="${x.id}" title="Edit">✎</button><button class="icon-btn" data-del="${x.id}" title="Delete">✕</button></td></tr>`; }).join("") : `<tr><td colspan="7" class="empty">No tasks in this view.</td></tr>`) + "</tbody>";
  $("task-table").querySelectorAll("[data-status]").forEach(s => s.onchange = () => { state.tasks.find(x => x.id === s.dataset.status).status = s.value; commit(); });
  $("task-table").querySelectorAll("[data-edit]").forEach(b => b.onclick = () => taskModal(state.tasks.find(x => x.id === b.dataset.edit)));
  $("task-table").querySelectorAll("[data-del]").forEach(b => b.onclick = () => { if (confirm("Delete this task?")) { state.tasks = state.tasks.filter(x => x.id !== b.dataset.del); commit(); } });
}

/* ---- data page */
function renderData() {
  const m = SOURCE.metrics, ck = SOURCE.checkin, src = SOURCE.source;
  $("reset-dataset").hidden = !src.custom;
  const facts = [
    ["Workbook", src.file], ["Last rebuilt", src.builtAt], ["Event", `${SOURCE.event.name} · ${SOURCE.event.dates}`], ["History window", `${SOURCE.event.historyStart} → ${SOURCE.event.historyEnd}`],
    ["People by type", Object.entries(m.peopleByType).map(([k, v]) => `${k} ${fmt(v)}`).join(" · ")], ["Campaigns", SOURCE.campaigns.length],
    ["Goal versions", SOURCE.targetVersions.map(v => `${v.version} (${v.effective})`).join(" → ")], ["Attended both days", fmt(ck.attendedBothDays)],
  ];
  $("data-facts").innerHTML = facts.map(([k, v]) => `<div class="fact"><span>${k}</span><strong>${esc(v)}</strong></div>`).join("");
  const q = [
    ["Daily marketing", m.dailyMarketingSourceRows, m.uniqueMarketingActivityIds, "activity_id"],
    ["Registration history", m.historySourceRows, m.uniqueHistoryIds, "history_id"],
    ["Check-ins", ck.sourceRows, ck.uniqueEvents, "event_id"],
    ["Registrations", m.sourceRegistrationRecords, m.registrations, `external only (${m.nonExternalRegistrationsExcluded} internal/test excluded)`],
    ["Verified admissions → people", ck.verifiedAdmissionEvents, m.attended, "unique external person_id"],
  ];
  $("quality-table").innerHTML = `<thead><tr><th class="l">Table</th><th>Source rows</th><th>Used</th><th>Removed</th><th class="l">Key</th></tr></thead><tbody>` +
    q.map(([a, b, c, d]) => `<tr><td class="l">${a}</td><td class="num">${fmt(b)}</td><td class="num">${fmt(c)}</td><td class="num">${fmt(b - c)}</td><td class="l">${esc(d)}</td></tr>`).join("") + "</tbody>";
}
async function uploadWorkbook(e) {
  const f = e.target.files[0]; e.target.value = "";
  if (!f) return;
  toast("Uploading and rebuilding…");
  try {
    const r = await fetch("/api/dataset", { method: "POST", headers: { "X-Filename": f.name }, body: f });
    const j = await r.json();
    if (!r.ok) throw new Error(j.error || "Upload failed");
    await reloadData(); toast(`Loaded ${j.file} — every view rebuilt`);
  } catch (err) { toast(err.message); }
}
async function resetWorkbook() {
  if (!confirm("Restore the original workbook?")) return;
  await fetch("/api/dataset/reset", { method: "POST" }); await reloadData(); toast("Original workbook restored");
}
async function reloadData() {
  await loadSource();
  const ids = new Set(SOURCE.campaigns.map(c => c.id));
  Object.keys(state.overrides).forEach(k => { if (!ids.has(k)) delete state.overrides[k]; });
  state = normalise(state); commit();
}
function exportCsv() {
  const cs = campaigns(), t = totals();
  const rows = [["campaign_id", "campaign", "owner", "spend_inr", "identified", "registrations", "confirmed", "attended", "show_up_pct", "cost_per_attendee_inr", "call"],
    ...cs.map(c => [c.id, c.name, c.owner, c.spend, c.identified, c.registrations, c.confirmed, c.attended, c.show.toFixed(1), c.cpa?.toFixed(2) ?? "", c.decision]),
    ["TOTAL", "incl. walk-ins", "", t.spend, t.identified, t.registrations, t.confirmed, t.attended, t.show.toFixed(1), t.cpa.toFixed(2), ""]];
  const csv = rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(",")).join("\n");
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" })); a.download = "campusfest-campaigns.csv"; a.click();
}

/* ------------------------------------------------------------------ charts */
function lineChart(el, labels, series, yfmt, legendEl) {
  const W = el.clientWidth || 520, H = el.clientHeight || 230, L = 46, R = 10, T = 10, B = 24;
  const max = Math.max(1, ...series.flatMap(s => s.values)) * 1.08, n = labels.length;
  const x = i => L + (n === 1 ? 0 : (i * (W - L - R)) / (n - 1)), y = v => T + (H - T - B) * (1 - v / max);
  const ticks = [0, 0.25, 0.5, 0.75, 1].map(f => f * max);
  const path = s => s.values.map((v, i) => s.step && i ? `H${x(i)}V${y(v)}` : `${i ? "L" : "M"}${x(i)},${y(v)}`).join("");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}"><g class="axis">${ticks.map(v => `<line class="grid-line" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 6}" y="${y(v) + 3}" text-anchor="end">${yfmt(v)}</text>`).join("")}
    ${labels.map((l, i) => i % Math.ceil(n / 7) === 0 || i === n - 1 ? `<text x="${x(i)}" y="${H - 6}" text-anchor="middle">${l}</text>` : "").join("")}</g>
    ${series.map(s => `<path d="${path(s)}" fill="none" stroke="${s.color}" stroke-width="${s.dash ? 1.5 : 2.2}" ${s.dash ? 'stroke-dasharray="4 4"' : ""} stroke-linejoin="round"/>`).join("")}
    <line class="hover-line" x1="0" x2="0" y1="${T}" y2="${H - B}" stroke="#c9d1cd" opacity="0"/>
    <rect x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}" fill="transparent"/></svg>`;
  if (legendEl) legendEl.innerHTML = series.map(s => `<span><i class="${s.dash ? "dash" : ""}" style="background:${s.color}"></i>${s.name}</span>`).join("");
  const svg = el.querySelector("svg"), hl = svg.querySelector(".hover-line"), tip = $("tooltip");
  svg.onmousemove = e => {
    const r = svg.getBoundingClientRect(), px = ((e.clientX - r.left) / r.width) * W;
    const i = Math.max(0, Math.min(n - 1, Math.round(((px - L) / (W - L - R)) * (n - 1))));
    hl.setAttribute("x1", x(i)); hl.setAttribute("x2", x(i)); hl.setAttribute("opacity", 1);
    tip.innerHTML = `<div class="tt-title">Week ending ${labels[i]}</div>` + series.map(s => `<div class="tt-row"><i style="background:${s.color}"></i>${s.name}<b style="margin-left:auto">${s.name.match(/spend|budget/i) ? money(s.values[i]) : fmt(s.values[i])}</b></div>`).join("");
    tip.style.left = Math.min(innerWidth - 200, e.clientX + 14) + "px"; tip.style.top = e.clientY + 14 + "px"; tip.classList.add("show");
  };
  svg.onmouseleave = () => { tip.classList.remove("show"); hl.setAttribute("opacity", 0); };
}
function barChart(el, rows, blended) {
  const W = el.clientWidth || 520, H = el.clientHeight || 230, L = 140, R = 56, T = 6, rowH = (H - T - 18) / Math.max(rows.length, 1);
  const max = Math.max(blended, ...rows.map(r => r.cpa)) * 1.05, x = v => L + (W - L - R) * (v / max);
  const color = d => ({ scale: "var(--green)", change: "var(--amber)", stop: "var(--red)" }[d]);
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}">${rows.map((r, i) => `<g><text x="${L - 8}" y="${T + i * rowH + rowH / 2 + 4}" text-anchor="end" font-size="11.5" fill="var(--ink-2)">${esc(r.name)}</text>
    <rect x="${L}" y="${T + i * rowH + rowH * 0.18}" width="${Math.max(2, x(r.cpa) - L)}" height="${rowH * 0.64}" rx="4" fill="${color(r.decision)}" opacity=".85"/>
    <text x="${x(r.cpa) + 6}" y="${T + i * rowH + rowH / 2 + 4}" font-size="11.5" font-weight="700" fill="var(--ink)">${money(r.cpa)}</text></g>`).join("")}
    <line x1="${x(blended)}" x2="${x(blended)}" y1="${T}" y2="${H - 16}" stroke="#16201c" stroke-dasharray="4 4"/><text x="${x(blended)}" y="${H - 3}" text-anchor="middle" font-size="10.5" fill="var(--muted)">blended ${money(blended)}</text></svg>`;
}

/* ------------------------------------------------------------------ modals */
function modal(title, fields, values, onSave) {
  const root = $("modal-root");
  root.innerHTML = `<div class="modal-bg"><div class="modal" role="dialog" aria-modal="true"><h2>${esc(title)}</h2><form>${fields.map(f => {
    const v = values[f.k] ?? f.def ?? "", full = f.full ? "full" : "";
    if (f.type === "select") return `<label class="${full}">${f.label}<select name="${f.k}">${f.options.map(o => `<option value="${esc(o[0])}" ${String(o[0]) === String(v) ? "selected" : ""}>${esc(o[1])}</option>`).join("")}</select></label>`;
    if (f.type === "textarea") return `<label class="${full}">${f.label}<textarea name="${f.k}" rows="3">${esc(v)}</textarea></label>`;
    return `<label class="${full}">${f.label}<input name="${f.k}" type="${f.type || "text"}" value="${esc(v)}" ${f.req ? "required" : ""} ${f.type === "number" ? 'min="0"' : ""}></label>`;
  }).join("")}<div class="err"></div><div class="modal-actions"><button type="button" class="button quiet" data-x>Cancel</button><button class="button primary">Save</button></div></form></div></div>`;
  const close = () => (root.innerHTML = "");
  root.querySelector("[data-x]").onclick = close;
  root.querySelector(".modal-bg").onclick = e => { if (e.target.classList.contains("modal-bg")) close(); };
  root.querySelector("form").onsubmit = e => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target).entries());
    const err = onSave(data);
    if (err) root.querySelector(".err").textContent = err; else close();
  };
  root.querySelector("input,select,textarea")?.focus();
}
function taskModal(task) {
  const opts = [["", "—"], ...SOURCE.campaigns.map(c => [c.id, c.name])];
  modal(task ? "Edit task" : "New task", [
    { k: "title", label: "Title", full: true, req: true }, { k: "description", label: "Description", type: "textarea", full: true },
    { k: "owner", label: "Owner", req: true }, { k: "due", label: "Due date", type: "date" },
    { k: "priority", label: "Priority", type: "select", options: [["High", "High"], ["Medium", "Medium"], ["Low", "Low"]], def: "Medium" },
    { k: "status", label: "Status", type: "select", options: ["To do", "In progress", "Blocked", "Done"].map(s => [s, s]), def: "To do" },
    { k: "campaign", label: "Campaign", type: "select", options: opts, full: true },
  ], task || {}, d => {
    if (!d.title.trim() || !d.owner.trim()) return "Title and owner are required.";
    if (task) Object.assign(task, d); else state.tasks.push({ id: uid(), ...d });
    commit(); toast(task ? "Task updated" : "Task added");
  });
}
function plannedModal(p) {
  modal(p ? "Edit planned campaign" : "New planned campaign", [
    { k: "name", label: "Campaign name", full: true, req: true }, { k: "channel", label: "Channel" }, { k: "owner", label: "Owner", req: true },
    { k: "start", label: "Start", type: "date" }, { k: "end", label: "End", type: "date" },
    { k: "budget", label: "Budget (₹)", type: "number" }, { k: "expected", label: "Expected attendees", type: "number" },
    { k: "notes", label: "Hypothesis / notes", type: "textarea", full: true },
  ], p || {}, d => {
    if (!d.name.trim() || !d.owner.trim()) return "Name and owner are required.";
    d.budget = Math.max(0, Number(d.budget) || 0); d.expected = Math.max(0, Number(d.expected) || 0);
    if (d.start && d.end && d.end < d.start) return "End date is before start date.";
    if (p) Object.assign(p, d); else state.planned.push({ id: uid(), ...d });
    commit(); toast(p ? "Planned campaign updated" : "Planned campaign added");
  });
}
function goalsModal() {
  const g = state.goals, src = pick(SOURCE.goals);
  modal("Goals & budget", [
    { k: "attended", label: `Verified attendees (workbook ${fmt(src.attended)})`, type: "number" }, { k: "registrations", label: `Registrations (workbook ${fmt(src.registrations)})`, type: "number" },
    { k: "identified", label: `Identified people (workbook ${fmt(src.identified)})`, type: "number" }, { k: "budget", label: `Budget ₹ (workbook ${fmt(src.budget)})`, type: "number" },
  ], g, d => {
    const o = {};
    for (const k of Object.keys(src)) { const v = Math.round(Number(d[k])); if (!Number.isFinite(v) || v <= 0) return "Goals must be positive numbers."; if (v !== src[k]) o[k] = v; }
    state.goalOverrides = o; commit(); toast("Goals updated — every view recalculated");
  });
}
function toast(msg) { const t = $("toast"); t.textContent = msg; t.classList.add("show"); clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("show"), 2600); }

/* ------------------------------------------------------------------ analyst */
function analystContext() {
  const t = totals(), pm = planModel(), { bets, cut } = betRows(pm), g = state.goals;
  const r = v => Math.round(v * 10) / 10;
  return {
    today: today(), event: `${SOURCE.event.name}, ${SOURCE.event.dates}, Bengaluru (history ${SOURCE.event.historyStart}..${SOURCE.event.historyEnd})`,
    source: SOURCE.source.file, goals: g, goalHistory: SOURCE.targetVersions,
    totals: { identified: t.identified, registrations: t.registrations, confirmed: t.confirmed, cancelled: t.cancelled, waitlisted: t.waitlisted, interested: t.interested,
      attended: t.attended, confirmedAttended: t.confirmedAttended, walkIns: t.walkIns, confirmedNoShow: t.noShow, unregisteredLeads: t.unregistered,
      showUpPct: r(t.show), spend: t.spend, costPerAttendee: r(t.cpa), budgetLeft: g.budget - t.spend,
      impressions: t.impressions, clicks: t.clicks, sessions: t.sessions, registrationStarts: t.starts, reachSummedDaily: t.reach },
    campaignCols: "id,name,owner,spend,identified,registrations,confirmed,attended,showUpPct,showUp95CI,costPerAttendee,regRatePct,call,editedFields",
    campaigns: campaigns().map(c => { const [lo, hi] = wilson(c.confirmedAttended, c.confirmed); return [c.id, c.name, c.owner, c.spend, c.identified, c.registrations, c.confirmed, c.attended, r(c.show), `${r(lo)}-${r(hi)}`, c.cpa == null ? null : r(c.cpa), r(c.regRate), c.decision, c.edited.join("|")]; }),
    thresholds: state.thresholds,
    stats: "Show-up differs across campaigns: chi-square(6)=253.8, p=6.4e-52 (original workbook). Pairwise Fisher+Holm: College Partnerships, Referrals, Organic, Community, Ambassadors each beat Paid Social and Creators (adj p<1e-8); the top five are not significantly different from each other except Ambassadors vs College (adj p=8e-5). Attribution is first-touch and observational.",
    checkins: { note: "external people only", verifiedAdmissionEvents: SOURCE.checkin.verifiedAdmissionEvents, verifiedBySource: SOURCE.checkin.sourceOfVerified, resultOfAllEvents: SOURCE.checkin.result, uniqueAttendeesFirstEntryByDay: SOURCE.checkin.firstEntryByDay, attendedBothDays: SOURCE.checkin.attendedBothDays },
    engagementEvents: SOURCE.engagement,
    monthly: SOURCE.monthly || [],
    weeklyCols: "weekEnding(Sun),cumRegistrations,newRegistrations,cumConfirmed,cumIdentified,cumNetSpend,registrationGoalInForce",
    weekly: SOURCE.weekly.map((w, i, arr) => [w.date, w.registrations, w.registrations - (arr[i - 1]?.registrations || 0), w.confirmed, w.identified, w.spend, w.goalRegistrations]),
    plan: { preset: state.plan.preset, budget: pm.budget, spend: Math.round(pm.spend), projectedAttendees: Math.round(pm.attended), costPerAttendee: r(pm.cpa), showUpLiftPts: state.plan.lift,
      beta: state.plan.beta, capacityPerDay: pm.cap || "not set", peakDayLoad: Math.round(pm.peak), capped: !!pm.capped,
      channels: pm.rows.map(x => [x.name, x.spend, Math.round(x.attended), Math.round(x.attended - x.base)]),
      model: "attendees_c = 2025 confirmed_c x (plan spend / 2025 spend)^beta x (show-up_c + lift) ; walk-ins held at 2025; beta is an assumption (daily data cannot identify it)" },
    scenarios: Object.keys(PRESETS).map(k => { const sp = { ...presetPlan(k), capacity: state.plan.capacity, dayShare: state.plan.dayShare }; const x = planModel(sp);
      return { name: PRESETS[k].label, budget: sp.budget, spend: Math.round(x.spend), projectedAttendees: Math.round(x.attended), costPerAttendee: r(x.cpa), showUpLiftPts: sp.lift, peakDayLoad: Math.round(x.peak), capacityPerDay: x.cap || "not set", capped: !!x.capped }; }),
    rankedBets: bets.map((b, i) => [i + 1, b.name, Math.round(b.inc), b.extra, b.confidence]), deprioritised: cut.map(c => [c.name, Math.round(c.inc), c.extra]),
    goalGapCalculator: { target: state.gap.target ?? state.goals.attended, showUpPct: state.gap.rate },
    plannedCampaigns: state.planned.map(p => [p.name, p.owner, p.start, p.end, p.budget, p.expected]),
    tasks: state.tasks.map(x => [x.title, x.owner, x.due || "", x.priority, x.status]),
    notInData: "ticket price/revenue, venue capacity (only the plan assumption), demographics/college of attendees, unique reach, sponsor data, competitor events, weather, satisfaction/NPS, real-time 2026 data",
  };
}

async function loadThreads() {
  try { chat.threads = (await (await fetch("/api/threads")).json()).threads || []; } catch (_) { chat.threads = []; }
  renderThreads();
}
async function loadMemories() {
  try { chat.memories = (await (await fetch("/api/memories")).json()).memories || []; } catch (_) { chat.memories = []; }
  $("memory-list").innerHTML = chat.memories.length ? chat.memories.map(m => `<div class="memory"><span>${esc(m.note)}</span><button class="icon-btn" data-forget="${m.id}" title="Forget">✕</button></div>`).join("") : `<div class="hint" style="padding:0 2px">Ask the analyst to “remember” a fact and it is kept across chats.</div>`;
  $("memory-list").querySelectorAll("[data-forget]").forEach(b => b.onclick = async () => { await fetch("/api/memories/" + b.dataset.forget, { method: "DELETE" }); loadMemories(); });
}
function renderThreads() {
  $("thread-list").innerHTML = chat.threads.length ? chat.threads.map(t => `<div class="thread ${t.id === chat.threadId ? "on" : ""}" data-thread="${t.id}"><span>${esc(t.title)}</span><button class="icon-btn" data-del-thread="${t.id}" title="Delete">✕</button></div>`).join("") : `<div class="hint" style="padding:0 2px">No conversations yet.</div>`;
  $("thread-list").querySelectorAll("[data-thread]").forEach(el => el.onclick = e => { if (!e.target.closest("[data-del-thread]")) openThread(el.dataset.thread); });
  $("thread-list").querySelectorAll("[data-del-thread]").forEach(b => b.onclick = async () => { await fetch("/api/threads/" + b.dataset.delThread, { method: "DELETE" }); if (chat.threadId === b.dataset.delThread) newChat(); loadThreads(); });
}
async function openThread(id) {
  if (chat.busy) return;
  chat.threadId = id;
  try { chat.messages = (await (await fetch("/api/threads/" + id)).json()).messages || []; } catch (_) { chat.messages = []; }
  renderThreads(); renderChat();
}
function newChat() { if (chat.busy) return; chat.threadId = null; chat.messages = []; renderThreads(); renderChat(); $("chat-input").focus(); }

function renderChat() {
  const box = $("chat-messages");
  $("chips").style.display = chat.messages.length ? "none" : "";
  if (!chat.messages.length) {
    const t = totals();
    box.innerHTML = `<div class="welcome"><h2>Growth Analyst</h2><p>Ask about funnel, campaigns, budget, the plan or tasks. Answers use the current workspace — ${fmt(t.attended)} attendees, ${lakh(t.spend)} spend, ${state.tasks.filter(x => x.status !== "Done").length} open tasks.</p></div>`;
    return;
  }
  box.innerHTML = chat.messages.map(msgHtml).join("");
  bindOffers(box);
  scrollChat();
}
function msgHtml(m, i) {
  if (m.role === "user") return `<div class="msg user">${esc(m.content)}</div>`;
  const meta = m.meta || {};
  const offers = (meta.taskOffers || []).map((o, j) => offerHtml(o, i, j, (meta.offerState || {})[j])).join("");
  const mem = (meta.memories || []).map(n => `<div class="memo">Saved to memory: “${esc(n)}”</div>`).join("");
  const body = m.pending ? (m.content ? md(m.content) + `<span class="cursor"></span>` : `<div class="status-line"><span class="typing"><i></i><i></i><i></i></span>${esc(m.status || "Thinking…")}</div>`) : md(m.content || "");
  return `<div class="msg assistant"><div class="avatar">✦</div><div><div class="md">${body}</div>${offers}${mem}</div></div>`;
}
function offerHtml(o, i, j, st) {
  const cname = SOURCE.campaigns.find(c => c.id === o.campaign_id || c.name.toLowerCase() === String(o.campaign_id || "").toLowerCase())?.name;
  return `<div class="task-offer ${st ? "done" : ""}"><div class="to-head">${st === "created" ? "✓ Added to work queue" : st === "dismissed" ? "Dismissed" : "Proposed task — confirm to add"}</div><strong>${esc(o.title)}</strong><p>${esc(o.description)}</p>
    <div class="meta">Owner: ${esc(o.owner || "—")} · Due: ${esc(o.due || "—")} · Priority: ${esc(o.priority)}${cname ? " · " + esc(cname) : ""}</div>
    <div class="to-actions"><button class="button primary" data-accept="${i}:${j}">Add to work queue</button><button class="button quiet" data-edit-offer="${i}:${j}">Edit first</button><button class="button quiet" data-dismiss="${i}:${j}">Dismiss</button></div></div>`;
}
function bindOffers(box) {
  const get = s => { const [i, j] = s.split(":").map(Number); return { m: chat.messages[i], j }; };
  const mark = async (m, j, val) => {
    m.meta = m.meta || {}; m.meta.offerState = { ...(m.meta.offerState || {}), [j]: val };
    if (m.id) fetch(`/api/messages/${m.id}/meta`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ offerState: m.meta.offerState }) }).catch(() => {});
    renderChat();
  };
  const toTask = o => ({ title: o.title, description: o.description, owner: o.owner || "Growth team", due: /^\d{4}-\d{2}-\d{2}$/.test(o.due || "") && o.due >= today() ? o.due : "", priority: o.priority || "Medium", status: "To do", campaign: (SOURCE.campaigns.find(c => c.id === o.campaign_id || c.name.toLowerCase() === String(o.campaign_id || "").toLowerCase()) || SOURCE.campaigns.find(c => (o.title + " " + o.description).toLowerCase().includes(c.name.toLowerCase())) || {}).id || "" });
  box.querySelectorAll("[data-accept]").forEach(b => b.onclick = () => { const { m, j } = get(b.dataset.accept); state.tasks.push({ id: uid(), ...toTask(m.meta.taskOffers[j]) }); commit(); mark(m, j, "created"); toast("Task added to the work queue"); });
  box.querySelectorAll("[data-dismiss]").forEach(b => b.onclick = () => { const { m, j } = get(b.dataset.dismiss); mark(m, j, "dismissed"); });
  box.querySelectorAll("[data-edit-offer]").forEach(b => b.onclick = () => {
    const { m, j } = get(b.dataset.editOffer), draft = toTask(m.meta.taskOffers[j]);
    taskModal(null); // open blank, then prefill
    const f = document.querySelector(".modal form");
    Object.entries(draft).forEach(([k, v]) => { if (f.elements[k]) f.elements[k].value = v; });
    const orig = f.onsubmit;
    f.onsubmit = e => { const n = state.tasks.length; orig(e); if (state.tasks.length > n) mark(m, j, "created"); };
  });
}
function scrollChat() { const s = $("chat-scroll"); s.scrollTop = s.scrollHeight; }
function updatePending(m) {
  const box = $("chat-messages"), last = box.lastElementChild;
  if (last) { last.outerHTML = msgHtml(m, chat.messages.length - 1); bindOffers(box); }
  const s = $("chat-scroll"); if (s.scrollHeight - s.scrollTop - s.clientHeight < 160) scrollChat();
}

async function sendChat() {
  const input = $("chat-input"), q = input.value.trim();
  if (!q || chat.busy) return;
  input.value = ""; input.style.height = "auto";
  chat.busy = true; $("send").disabled = true;
  if (!$("page-analyst").classList.contains("active")) navigate("analyst");
  chat.messages.push({ role: "user", content: q });
  const a = { role: "assistant", content: "", pending: true, meta: { taskOffers: [], memories: [] } };
  chat.messages.push(a); renderChat();
  let serverHasUser = false;
  try {
    if (!AI) throw new Error("offline");
    const r = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: q, threadId: chat.threadId, context: analystContext() }) });
    if (!r.ok || !r.body) throw new Error("offline");
    const reader = r.body.getReader(), dec = new TextDecoder(); let buf = "", done = false, fallback = false;
    let raf = 0; const paint = () => { raf = 0; updatePending(a); };
    while (!done) {
      const { value, done: end } = await reader.read();
      if (end) break;
      buf += dec.decode(value, { stream: true });
      let k;
      while ((k = buf.indexOf("\n\n")) >= 0) {
        const block = buf.slice(0, k); buf = buf.slice(k + 2);
        const ev = (block.match(/^event: (.*)$/m) || [])[1], dl = (block.match(/^data: (.*)$/m) || [])[1];
        if (!ev || dl == null) continue;
        const d = JSON.parse(dl);
        if (ev === "thread") { chat.threadId = d.threadId; serverHasUser = true; }
        else if (ev === "delta") { a.content += d.text; a.status = ""; }
        else if (ev === "status") a.status = d.text;
        else if (ev === "task") a.meta.taskOffers.push(d);
        else if (ev === "memory") { a.meta.memories.push(d.note); loadMemories(); }
        else if (ev === "done") { a.id = d.messageId; done = true; }
        else if (ev === "fallback") { fallback = true; done = true; }
        if (!raf) raf = requestAnimationFrame(paint);
      }
    }
    if (fallback || !a.content.trim()) throw new Error("fallback");
  } catch (_) {
    const ans = localAnswer(q, chat.messages.slice(0, -2));
    a.content = ans.text; a.meta.taskOffers = ans.offers || [];
    try {
      const tid = chat.threadId || uid() + uid().slice(0, 4);
      const items = (serverHasUser ? [] : [{ role: "user", content: q }]).concat([{ role: "assistant", content: a.content, meta: a.meta }]);
      const j = await (await fetch(`/api/threads/${tid}/messages`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ messages: items }) })).json();
      chat.threadId = tid; a.id = j.ids?.[j.ids.length - 1];
    } catch (_) {}
  }
  a.pending = false; chat.busy = false; $("send").disabled = false;
  renderChat(); loadThreads();
}

/* Local analyst: deterministic answers from the same workspace numbers, used when the live analyst is unreachable. */
function localAnswer(q, history) {
  const s = q.toLowerCase(), t = totals(), g = state.goals, cs = campaigns(), pm = planModel();
  const lastUser = [...history].reverse().find(m => m.role === "user")?.content.toLowerCase() || "";
  const mentioned = cs.filter(c => s.includes(c.name.toLowerCase()) || s.includes(c.name.toLowerCase().split(" ")[0]) || s.includes(c.id.toLowerCase()));
  const tbl = rows => "| Campaign | Spend | Attendees | Show-up | Cost / attendee | Call |\n|---|---:|---:|---:|---:|---|\n" + rows.map(c => `| ${c.name} | ${money(c.spend)} | ${fmt(c.attended)} | ${p1(c.show)} | ${c.cpa == null ? "—" : money(c.cpa)} | ${c.decision} |`).join("\n");
  const missing = [["revenue", "ticket revenue"], ["ticket", "ticket pricing or revenue"], ["profit", "profit"], ["roi", "revenue (needed for ROI)"], ["capacity", "venue capacity"], ["gender", "attendee demographics"], ["age", "attendee demographics"], ["demograph", "attendee demographics"], ["weather", "weather"], ["competitor", "competitor events"], ["sponsor", "sponsor data"], ["nps", "satisfaction / NPS"], ["satisf", "satisfaction / NPS"], ["unique reach", "unique (de-duplicated) reach"], ["which college", "the college each attendee belongs to"]];
  const miss = missing.find(([k]) => s.includes(k));
  if (miss && !/\bremember\b/.test(s) && !(miss[0] === "capacity" && /plan|peak|stretch|base/.test(s))) return { text: `The workspace doesn't contain **${miss[1]}**, so I can't answer that without guessing.\n\nWhat I can tell you instead:\n- ${fmt(t.attended)} verified attendees on ${money(t.spend)} spend (${money(t.cpa)} each)\n- Show-up ${p1(t.show)} (${fmt(t.confirmedAttended)} / ${fmt(t.confirmed)} confirmed)\n\nIf you add the missing figure (for example as a planned-campaign note or a memory), I can use it.` };
  if (/\bremember\b/.test(s) && !/what do you remember|do you remember/.test(s)) {
    const note = q.replace(/^\s*(please\s+)?remember( that)?\s*/i, "").trim();
    fetch("/api/memories", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ note }) }).then(loadMemories).catch(() => {});
    return { text: `Saved to memory: **${note}**. I'll use it in future conversations.` };
  }
  if (/task|action|next|do next|create/.test(s)) {
    const worst = cs.slice().sort((a, b) => a.show - b.show)[0];
    const offer = { title: `Run 24-hour show-up test on ${worst.name} + all confirmed`, description: `${fmt(t.noShow)} confirmed registrants (${p1(100 - t.show)}) did not attend; ${worst.name} shows up at ${p1(worst.show)}. Randomize 1:1 within campaign; KPI: verified check-in rate.`, owner: worst.owner, due: "", priority: "High", campaign_id: worst.id };
    return { text: `The biggest recoverable leak is **${fmt(t.noShow)} confirmed no-shows** (${p1(100 - t.show)} of ${fmt(t.confirmed)}). I suggest a randomized 24-hour show-up test, starting where show-up is weakest (${worst.name}, ${p1(worst.show)}).\n\nI've drafted the task below — it is added only when you confirm.`, offers: [offer] };
  }
  if (mentioned.length === 1) {
    const c = mentioned[0], [lo, hi] = wilson(c.confirmedAttended, c.confirmed);
    return { text: `**${c.name}** (${c.owner}): ${money(c.spend)} spend → ${fmt(c.registrations)} registrations → ${fmt(c.confirmed)} confirmed → **${fmt(c.attended)} attendees**.\n\n- Show-up: ${fmt(c.confirmedAttended)} / ${fmt(c.confirmed)} = **${p1(c.show)}** (95% CI ${lo.toFixed(1)}–${hi.toFixed(1)}%) vs ${p1(t.show)} overall\n- Cost per attendee: ${money(c.spend)} / ${fmt(c.attended)} = **${c.cpa == null ? "—" : money(c.cpa)}** vs ${money(t.cpa)} blended\n- Call against current thresholds: **${c.decision}**` };
  }
  if (mentioned.length > 1 || /compare|vs|versus/.test(s)) return { text: `Comparison on current data:\n\n${tbl(mentioned.length > 1 ? mentioned : cs)}` };
  if (/scale|stop|cut|reallocat|budget shift|which campaign/.test(s)) {
    const by = d => cs.filter(c => c.decision === d).map(c => `${c.name} (${money(c.cpa)}, ${p1(c.show)})`).join(", ") || "none";
    return { text: `Against the current thresholds (scale ≤ ${money(state.thresholds.scaleCpa)} and ≥ ${state.thresholds.scaleShow}% show-up; stop ≥ ${money(state.thresholds.stopCpa)} or < ${state.thresholds.stopShow}%):\n\n- **Scale:** ${by("scale")}\n- **Change:** ${by("change")}\n- **Stop:** ${by("stop")}\n\nShow-up differences across campaigns are statistically significant (χ²(6) = 253.8, p < 0.001), but attribution is first-touch, so treat shifts as tests.` };
  }
  if (/bottleneck|leak|drop|funnel/.test(s)) return { text: `The largest leak is **confirmed → attended: ${fmt(t.noShow)} no-shows** (${p1(100 - t.show)} of ${fmt(t.confirmed)}).\n\n- Leads → registered: ${fmt(t.unregistered)} never registered\n- Registered → confirmed: ${fmt(t.notConfirmed)} lost (${fmt(t.cancelled)} cancelled, ${fmt(t.waitlisted)} waitlisted, ${fmt(t.interested)} interested)\n- Confirmed → attended: ${fmt(t.noShow)} no-shows` };
  if (/week|trend|pace|pacing/.test(s)) {
    const w = SOURCE.weekly; const rows = w.map((x, i) => `| ${x.date} | ${fmt(x.registrations)} | ${fmt(x.registrations - (w[i - 1]?.registrations || 0))} | ${money(x.spend)} |`).join("\n");
    return { text: `Cumulative registrations by week (workbook history):\n\n| Week ending | Registrations | New | Spend to date |\n|---|---:|---:|---:|\n${rows}` };
  }
  if (/plan|stretch|base case|projection|forecast/.test(s)) return { text: `Current plan (**${state.plan.preset}**): ${money(pm.spend)} spend → **${fmt(pm.attended)} projected attendees** at ${money(pm.cpa)} each (${pct(pm.attended, g.attended).toFixed(0)}% of the ${fmt(g.attended)} goal). It assumes a +${state.plan.lift}-point show-up lift and scale efficiency β = ${state.plan.beta}; both are assumptions, not observed results.` };
  if (/goal|target|track|progress|where are we/.test(s) || /^(and|what about)/.test(s) && /goal/.test(lastUser)) {
    return { text: `We are at **${fmt(t.attended)} verified attendees vs the ${fmt(g.attended)} goal** (${pct(t.attended, g.attended).toFixed(1)}%).\n\n| Metric | Actual | Goal | Gap |\n|---|---:|---:|---:|\n| Attendees | ${fmt(t.attended)} | ${fmt(g.attended)} | ${fmt(t.attended - g.attended)} |\n| Registrations | ${fmt(t.registrations)} | ${fmt(g.registrations)} | ${fmt(t.registrations - g.registrations)} |\n| Identified | ${fmt(t.identified)} | ${fmt(g.identified)} | ${fmt(t.identified - g.identified)} |\n| Spend | ${money(t.spend)} | ${money(g.budget)} | ${money(t.spend - g.budget)} |\n\nClosing the attendee gap needs ≈ ⌈${fmt(Math.max(0, g.attended - t.attended))} ÷ ${p1(t.show)}⌉ = ${fmt(Math.ceil(Math.max(0, g.attended - t.attended) / (t.show / 100)))} more confirmations.` };
  }
  if (/spend|budget|cost|cpa/.test(s)) return { text: `Spend is **${money(t.spend)}** of the ${money(g.budget)} budget (${p1(pct(t.spend, g.budget))}), leaving ${money(g.budget - t.spend)}. Blended cost per verified attendee: ${money(t.spend)} ÷ ${fmt(t.attended)} = **${money(t.cpa)}**.\n\n${tbl(cs.slice().sort((a, b) => a.cpa - b.cpa))}` };
  if (/show|no-show|attend/.test(s)) return { text: `Show-up is **${p1(t.show)}**: ${fmt(t.confirmedAttended)} of ${fmt(t.confirmed)} confirmed registrants checked in. Total verified attendees are ${fmt(t.attended)}, including ${fmt(t.walkIns)} walk-ins.` };
  return { text: `I can answer from the current workspace: goals vs actuals, campaign comparisons, the funnel, spend, weekly trend, the plan and tasks. Could you rephrase around one of those? For context: ${fmt(t.attended)} attendees, ${fmt(t.registrations)} registrations, ${money(t.spend)} spend.` };
}

/* Minimal, safe markdown: escape first, then format. */
function md(src) {
  const lines = esc(src).replace(/\r/g, "").split("\n"), out = [];
  const inline = s => s.replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>").replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>");
  for (let i = 0; i < lines.length;) {
    const l = lines[i];
    if (/^\s*\|.*\|\s*$/.test(l) && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1] || "")) {
      const cells = r => r.trim().replace(/^\||\|$/g, "").split("|").map(c => inline(c.trim()));
      const head = cells(l); i += 2; const body = [];
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) body.push(cells(lines[i++]));
      out.push(`<table><thead><tr>${head.map(h => `<th>${h}</th>`).join("")}</tr></thead><tbody>${body.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`);
      continue;
    }
    if (/^\s*([-*•]|\d+\.)\s+/.test(l)) {
      const ordered = /^\s*\d+\./.test(l), items = [];
      while (i < lines.length && /^\s*([-*•]|\d+\.)\s+/.test(lines[i])) items.push(inline(lines[i++].replace(/^\s*([-*•]|\d+\.)\s+/, "")));
      out.push(`<${ordered ? "ol" : "ul"}>${items.map(x => `<li>${x}</li>`).join("")}</${ordered ? "ol" : "ul"}>`);
      continue;
    }
    const h = l.match(/^#{1,4}\s+(.*)/);
    if (h) { out.push(`<h4>${inline(h[1])}</h4>`); i++; continue; }
    if (!l.trim()) { i++; continue; }
    const para = [];
    while (i < lines.length && lines[i].trim() && !/^\s*([-*•]|\d+\.)\s+|^#{1,4}\s|^\s*\|/.test(lines[i])) para.push(inline(lines[i++]));
    if (para.length) out.push(`<p>${para.join("<br>")}</p>`); else out.push(`<p>${inline(lines[i++])}</p>`);
  }
  return out.join("");
}

window.addEventListener("resize", () => { clearTimeout(window.__rz); window.__rz = setTimeout(() => state && renderAll(), 150); });
boot();

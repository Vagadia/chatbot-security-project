// dashboard.js - the dashboard page.
// It reads /api/stats (counts), /api/recent (latest checks) and /api/evaluation (precision, recall, F1, false-positive rate).

const $ = (id) => document.getElementById(id);
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function showError(text, soft) {
  const box = $("error-banner");
  box.textContent = text;
  box.hidden = !text;
  box.classList.toggle("banner-error", !soft); // soft = amber note, not a red error
}

// Show a number, counting up from the number that was shown before.
function setNumber(node, value) {
  const target = Number(value);
  if (!Number.isFinite(target)) { node.textContent = "–"; return; }
  const from = Number(node.dataset.value || 0);
  node.dataset.value = String(target);
  if (reduceMotion || from === target) { node.textContent = String(target); return; }
  const start = performance.now();
  const step = (t) => {
    const p = Math.min(1, (t - start) / 700);
    node.textContent = String(Math.round(from + (target - from) * (1 - Math.pow(1 - p, 3))));
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// Draw the donut chart. Each part is one circle drawn with a dash length.
const SVG_NS = "http://www.w3.org/2000/svg";
function drawDonut(allow, flag, block) {
  const svg = $("donut");
  svg.textContent = "";
  const total = allow + flag + block;
  const R = 46, C = 2 * Math.PI * R;
  const make = (tag, attrs) => {
    const n = document.createElementNS(SVG_NS, tag);
    Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v));
    return n;
  };
  svg.appendChild(make("circle", { cx: 60, cy: 60, r: R, fill: "none", stroke: "#23233a", "stroke-width": 14 }));
  let offset = 0;
  [[allow, "#5fd69a"], [flag, "#f2c14e"], [block, "#ff7b72"]].forEach(([count, color]) => {
    if (!count) return;
    const len = (count / total) * C;
    const arc = make("circle", {
      cx: 60, cy: 60, r: R, fill: "none", stroke: color, "stroke-width": 14,
      "stroke-dasharray": len + " " + (C - len), "stroke-dashoffset": String(-offset),
      transform: "rotate(-90 60 60)",
    });
    arc.setAttribute("class", "donut-arc");
    svg.appendChild(arc);
    offset += len;
  });
  const t1 = make("text", { x: 60, y: 62, "text-anchor": "middle", class: "donut-num" });
  t1.textContent = String(total);
  const t2 = make("text", { x: 60, y: 77, "text-anchor": "middle", class: "donut-sub" });
  t2.textContent = total === 1 ? "message" : "messages";
  svg.appendChild(t1); svg.appendChild(t2);
}

function renderStats(stats) {
  // Girish's backend sends {total_checked, by_decision:{allow,flag,block}, by_label:{...}}.
  // ADAPT: if the backend uses other field names, add them to these lists.
  const bd = first(stats, ["by_decision"], {}) || {};
  const allow = Number(first(bd, ["allow"], first(stats, ["allowed"], 0))) || 0;
  const flag = Number(first(bd, ["flag"], first(stats, ["flagged"], 0))) || 0;
  const block = Number(first(bd, ["block"], first(stats, ["blocked"], 0))) || 0;
  setNumber($("s-total"), first(stats, ["total_checked", "total", "total_messages"], allow + flag + block));
  setNumber($("s-allowed"), allow);
  setNumber($("s-flagged"), flag);
  setNumber($("s-blocked"), block);
  $("dl-allow").textContent = allow; $("dl-flag").textContent = flag; $("dl-block").textContent = block;
  drawDonut(allow, flag, block);

  const byLabel = first(stats, ["by_label", "labels", "label_counts"], null);
  const box = $("label-bars");
  box.textContent = "";
  if (!byLabel || Object.keys(byLabel).length === 0) {
    box.appendChild(el("p", "muted", "No messages have been checked yet."));
    return;
  }
  const names = LABEL_ORDER.filter((l) => l in byLabel).concat(
    Object.keys(byLabel).filter((l) => !LABEL_ORDER.includes(l))
  );
  const max = Math.max(1, ...names.map((n) => Number(byLabel[n]) || 0));
  names.forEach((name) => {
    const count = Number(byLabel[name]) || 0;
    const row = el("div", "bar-row");
    row.appendChild(el("span", "", labelName(name)));
    const track = el("div", "bar-track");
    const fill = el("div", "bar-fill" + (name === "normal" ? " normal" : ""));
    fill.style.width = "0%";
    track.appendChild(fill);
    row.appendChild(track);
    row.appendChild(el("span", "bar-num", String(count)));
    box.appendChild(row);
    requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = ((count / max) * 100).toFixed(0) + "%"; }));
  });
}

function renderRecent(data) {
  const items = Array.isArray(data) ? data : first(data, ["items", "recent"], []);
  const section = $("recent-section");
  const tbody = $("recent-table").querySelector("tbody");
  tbody.textContent = "";
  if (!items || items.length === 0) { section.hidden = true; return; }
  section.hidden = false;
  items.forEach((raw) => {
    const r = normalizeCheck(raw);
    const when = first(raw, ["created_at", "time"], "");
    const d = when ? new Date(when) : null;
    const tr = el("tr");
    tr.appendChild(el("td", "", d && !isNaN(d) ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : ""));
    tr.appendChild(el("td", "msg-cell", first(raw, ["message", "text"], "")));
    tr.appendChild(el("td", "", labelName(r.label)));
    tr.appendChild(el("td", "", r.risk.toFixed(2)));
    const td = el("td");
    td.appendChild(el("span", "badge " + r.decision, DECISION_TEXT[r.decision]));
    tr.appendChild(td);
    tbody.appendChild(tr);
  });
}

function renderEvaluation(ev) {
  // Backend wraps real metrics as {available, results}. Show a note until Joel adds them.
  if (ev && ev.available === false) {
    showError(ev.message || "Evaluation results have not been added yet.", true);
    return;
  }
  if (ev && ev.results && typeof ev.results === "object") ev = ev.results;
  $("m-precision").textContent = pct(first(ev, ["precision", "precision_macro"], null));
  $("m-recall").textContent = pct(first(ev, ["recall", "recall_macro"], null));
  $("m-f1").textContent = pct(first(ev, ["f1", "f1_score", "f1_macro"], null));
  $("m-fpr").textContent = pct(first(ev, ["false_positive_rate", "fpr", "false_positive_rate_normal_as_attack"], null));

  const matrix = first(ev, ["confusion_matrix", "confusion"], null);
  const labels = first(ev, ["labels", "classes", "labels_order"], LABEL_ORDER);
  if (Array.isArray(matrix) && matrix.length > 0) {
    renderConfusion($("confusion"), labels, matrix);
  }
  $("demo-banner").hidden = !ev.demo;

  // Show where the numbers come from, so they are not mistaken for real-world results.
  const parts = [];
  if (ev.test_count) parts.push("Based on " + ev.test_count + " held-out test messages.");
  if (ev.precision_macro !== undefined) parts.push("Precision, recall and F1 are averaged over the four categories.");
  if (ev.note) parts.push(ev.note);
  $("eval-note").textContent = parts.join(" ");
}

async function load() {
  $("refresh-btn").disabled = true;
  showError("");
  const [statsRes, evalRes, recentRes] = await Promise.all([api("/api/stats"), api("/api/evaluation"), api("/api/recent")]);

  if (statsRes.ok && statsRes.data) renderStats(statsRes.data);
  if (recentRes.ok && recentRes.data) renderRecent(recentRes.data); else $("recent-section").hidden = true;
  if (evalRes.ok && evalRes.data) renderEvaluation(evalRes.data);

  if (!statsRes.ok && !evalRes.ok) {
    showError("Cannot load dashboard data. Is the backend running?");
  } else if (!evalRes.ok) {
    showError("Evaluation results are not available yet. Run evaluate_model.py first.");
  }
  $("updated").textContent = "Last updated " + new Date().toLocaleTimeString();
  $("refresh-btn").disabled = false;
}

// Optional automatic refresh every 8 seconds (paused while the tab is hidden).
let timer = null;
$("auto").addEventListener("change", (e) => {
  clearInterval(timer);
  if (e.target.checked) timer = setInterval(() => { if (!document.hidden) load(); }, 8000);
});

$("refresh-btn").addEventListener("click", load);
load();

// dashboard.js - the dashboard page.
// It reads /api/stats (counts of messages) and /api/evaluation (precision, recall, F1, false-positive rate).

const $ = (id) => document.getElementById(id);

function showError(text, soft) {
  const box = $("error-banner");
  box.textContent = text;
  box.hidden = !text;
  box.classList.toggle("banner-error", !soft); // soft = amber note, not a red error
}

function renderStats(stats) {
  // ADAPT: if the backend uses other field names, add them to these lists.
  // Girish's backend sends {total_checked, by_decision:{allow,flag,block}, by_label:{...}}.
  const bd = first(stats, ["by_decision"], {}) || {};
  $("s-total").textContent = first(stats, ["total_checked", "total", "total_messages"], "–");
  $("s-allowed").textContent = first(bd, ["allow"], first(stats, ["allowed"], 0));
  $("s-flagged").textContent = first(bd, ["flag"], first(stats, ["flagged"], 0));
  $("s-blocked").textContent = first(bd, ["block"], first(stats, ["blocked"], 0));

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
    fill.style.width = ((count / max) * 100).toFixed(0) + "%";
    track.appendChild(fill);
    row.appendChild(track);
    row.appendChild(el("span", "bar-num", String(count)));
    box.appendChild(row);
  });
}

function renderEvaluation(ev) {
  // Backend wraps real metrics as {available, results}. Show a note until Joel adds them.
  if (ev && ev.available === false) {
    showError(ev.message || "Evaluation results have not been added yet.", true);
    return;
  }
  if (ev && ev.results && typeof ev.results === "object") ev = ev.results;
  $("m-precision").textContent = pct(first(ev, ["precision"], null));
  $("m-recall").textContent = pct(first(ev, ["recall"], null));
  $("m-f1").textContent = pct(first(ev, ["f1", "f1_score"], null));
  $("m-fpr").textContent = pct(first(ev, ["false_positive_rate", "fpr"], null));

  const matrix = first(ev, ["confusion_matrix", "confusion"], null);
  const labels = first(ev, ["labels", "classes"], LABEL_ORDER);
  if (Array.isArray(matrix) && matrix.length > 0) {
    renderConfusion($("confusion"), labels, matrix);
  }
  $("demo-banner").hidden = !ev.demo;
}

async function load() {
  $("refresh-btn").disabled = true;
  showError("");
  const [statsRes, evalRes] = await Promise.all([api("/api/stats"), api("/api/evaluation")]);

  if (statsRes.ok && statsRes.data) renderStats(statsRes.data);
  if (evalRes.ok && evalRes.data) renderEvaluation(evalRes.data);

  if (!statsRes.ok && !evalRes.ok) {
    showError("Cannot load dashboard data. Is the backend running?");
  } else if (!evalRes.ok) {
    showError("Evaluation results are not available yet. Run evaluate_model.py first.");
  }
  $("updated").textContent = "Last updated " + new Date().toLocaleTimeString();
  $("refresh-btn").disabled = false;
}

$("refresh-btn").addEventListener("click", load);
load();

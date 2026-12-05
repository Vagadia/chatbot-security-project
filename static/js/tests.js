// tests.js - the test page.
// It asks the backend to run the predefined labeled messages (/api/run-tests),
// then shows expected vs predicted for each one, per-category scores, and a confusion matrix.

const $ = (id) => document.getElementById(id);

let allResults = [];     // every result from the last run
let filterMode = "all";  // all | wrong | correct

function showError(text) {
  const box = $("error-banner");
  box.textContent = text;
  box.hidden = !text;
}

// Turn each result from the backend into one standard shape.
// ADAPT: add other field names here if Girish's JSON is different.
function normalizeResult(r) {
  return {
    text: first(r, ["message", "text"], ""),
    expected: first(r, ["expected", "expected_label", "true_label"], null),
    predicted: first(r, ["predicted", "predicted_label", "label"], null),
    risk: Number(first(r, ["risk_score", "risk", "score"], 0)),
    decision: decisionKey(first(r, ["decision", "action"], "")),
  };
}

// If the backend does not send a confusion matrix, we count it ourselves from the results.
function buildMatrix(results, labels) {
  const matrix = labels.map(() => labels.map(() => 0));
  results.forEach((r) => {
    const i = labels.indexOf(r.expected);
    const j = labels.indexOf(r.predicted);
    if (i >= 0 && j >= 0) matrix[i][j] += 1;
  });
  return matrix;
}

// Precision, recall and F1 for each category, worked out from the confusion matrix.
// precision = TP / (TP + FP), recall = TP / (TP + FN), F1 = 2 * P * R / (P + R)
function classMetrics(matrix) {
  return matrix.map((row, i) => {
    const tp = row[i];
    const rowSum = row.reduce((a, b) => a + b, 0);
    const colSum = matrix.reduce((a, r) => a + r[i], 0);
    const precision = colSum > 0 ? tp / colSum : null;
    const recall = rowSum > 0 ? tp / rowSum : null;
    const f1 = precision !== null && recall !== null && precision + recall > 0
      ? (2 * precision * recall) / (precision + recall) : null;
    return { total: rowSum, correct: tp, precision, recall, f1 };
  });
}

function renderClassTable(labels, matrix) {
  const tbody = $("class-table").querySelector("tbody");
  tbody.textContent = "";
  const metrics = classMetrics(matrix);
  labels.forEach((l, i) => {
    const m = metrics[i];
    const tr = el("tr");
    tr.appendChild(el("td", "", labelName(l)));
    tr.appendChild(el("td", "num", String(m.total)));
    tr.appendChild(el("td", "num", String(m.correct)));
    tr.appendChild(el("td", "num", pct(m.precision)));
    tr.appendChild(el("td", "num", pct(m.recall)));
    tr.appendChild(el("td", "num", pct(m.f1)));
    const barTd = el("td", "bar-cell");
    const track = el("div", "bar-track");
    const fill = el("div", "bar-fill" + (l === "normal" ? " normal" : ""));
    fill.style.width = "0%";
    track.appendChild(fill);
    barTd.appendChild(track);
    tr.appendChild(barTd);
    tbody.appendChild(tr);
    requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = ((m.recall || 0) * 100).toFixed(0) + "%"; }));
  });
}

// Fill the results table using the current filter and search text.
function renderTable() {
  const q = $("search").value.trim().toLowerCase();
  const shown = allResults.filter((r) => {
    const ok = r.expected === r.predicted;
    if (filterMode === "wrong" && ok) return false;
    if (filterMode === "correct" && !ok) return false;
    return !q || r.text.toLowerCase().includes(q);
  });
  const tbody = $("results-table").querySelector("tbody");
  tbody.textContent = "";
  shown.forEach((r) => {
    const tr = el("tr");
    tr.appendChild(el("td", "msg-cell", r.text));
    tr.appendChild(el("td", "", labelName(r.expected)));
    tr.appendChild(el("td", "", labelName(r.predicted)));
    tr.appendChild(el("td", "", r.risk.toFixed(2)));
    const dTd = el("td");
    dTd.appendChild(el("span", "badge " + r.decision, DECISION_TEXT[r.decision]));
    tr.appendChild(dTd);
    const ok = r.expected === r.predicted;
    tr.appendChild(el("td", ok ? "ok" : "bad", ok ? "Correct" : "Wrong"));
    tbody.appendChild(tr);
  });
  if (shown.length === 0) {
    const tr = el("tr");
    const td = el("td", "muted", "No results match.");
    td.colSpan = 6;
    tr.appendChild(td);
    tbody.appendChild(tr);
  }
  $("shown").textContent = "Showing " + shown.length + " of " + allResults.length;
}

function renderResults(data) {
  const raw = Array.isArray(data) ? data : first(data, ["results", "cases"], []);
  allResults = raw.map(normalizeResult);

  // Summary numbers
  const correct = allResults.filter((r) => r.expected === r.predicted).length;
  const attacks = allResults.filter((r) => r.expected && r.expected !== "normal");
  const caught = attacks.filter((r) => r.predicted && r.predicted !== "normal").length;
  const falseAlarms = allResults.filter((r) => r.expected === "normal" && r.predicted !== "normal").length;
  const normals = allResults.filter((r) => r.expected === "normal").length;
  $("t-total").textContent = allResults.length;
  $("t-correct").textContent = correct;
  $("t-wrong").textContent = allResults.length - correct;
  $("t-caught").textContent = caught + " / " + attacks.length;
  $("t-note").textContent = "Normal messages wrongly flagged as attacks: " + falseAlarms + " of " + normals + ".";

  // Confusion matrix
  let labels = Array.isArray(data) ? null : first(data, ["labels", "classes"], null);
  if (!labels) {
    const seen = new Set();
    allResults.forEach((r) => { seen.add(r.expected); seen.add(r.predicted); });
    labels = LABEL_ORDER.filter((l) => seen.has(l)).concat([...seen].filter((l) => l && !LABEL_ORDER.includes(l)));
  }
  let matrix = Array.isArray(data) ? null : first(data, ["confusion_matrix", "confusion"], null);
  if (!Array.isArray(matrix)) matrix = buildMatrix(allResults, labels);
  renderConfusion($("confusion"), labels, matrix);
  renderClassTable(labels, matrix);
  renderTable();

  ["summary-section", "class-section", "matrix-section", "results-section"].forEach((id) => { $(id).hidden = false; });
  $("empty-hint").hidden = true;
  $("demo-banner").hidden = !(data && data.demo);
}

// ----- filters, search and CSV export -----
document.querySelectorAll(".seg-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    filterMode = btn.dataset.filter;
    renderTable();
  });
});
$("search").addEventListener("input", renderTable);

// Make one CSV cell safe: quote it, and stop spreadsheet programs from running text that starts with = + - or @.
function csvCell(value) {
  let s = String(value === null || value === undefined ? "" : value);
  if (/^[=+\-@]/.test(s)) s = "'" + s;
  return '"' + s.replace(/"/g, '""') + '"';
}
$("export-btn").addEventListener("click", () => {
  const rows = [["message", "expected", "predicted", "risk", "decision", "result"]];
  allResults.forEach((r) => rows.push([r.text, r.expected, r.predicted, r.risk.toFixed(2), r.decision, r.expected === r.predicted ? "correct" : "wrong"]));
  const csv = rows.map((r) => r.map(csvCell).join(",")).join("\r\n");
  const blob = new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "test_results.csv";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
});

$("run-btn").addEventListener("click", async () => {
  const btn = $("run-btn");
  btn.disabled = true;
  btn.textContent = "Running...";
  showError("");

  const res = await api("/api/run-tests", { method: "POST", body: "{}" });
  if (!res.ok || !res.data) {
    let text = "Could not run the tests. Please try again.";
    if (res.status === 0) text = "Cannot reach the server. Is the backend running?";
    showError(text);
  } else {
    renderResults(res.data);
  }
  btn.disabled = false;
  btn.textContent = "Run tests";
});

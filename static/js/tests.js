// tests.js - the test page.
// It asks the backend to run the predefined labeled messages (/api/run-tests),
// then shows expected label vs predicted label for each one, plus a confusion matrix.

const $ = (id) => document.getElementById(id);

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

function renderResults(data) {
  const raw = Array.isArray(data) ? data : first(data, ["results", "cases"], []);
  const results = raw.map(normalizeResult);

  // Summary numbers
  const correct = results.filter((r) => r.expected === r.predicted).length;
  $("t-total").textContent = results.length;
  $("t-correct").textContent = correct;
  $("t-wrong").textContent = results.length - correct;

  // Table of expected vs predicted
  const tbody = $("results-table").querySelector("tbody");
  tbody.textContent = "";
  results.forEach((r) => {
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

  // Confusion matrix
  let labels = Array.isArray(data) ? null : first(data, ["labels", "classes"], null);
  if (!labels) {
    const seen = new Set();
    results.forEach((r) => { seen.add(r.expected); seen.add(r.predicted); });
    labels = LABEL_ORDER.filter((l) => seen.has(l)).concat([...seen].filter((l) => l && !LABEL_ORDER.includes(l)));
  }
  let matrix = Array.isArray(data) ? null : first(data, ["confusion_matrix", "confusion"], null);
  if (!Array.isArray(matrix)) matrix = buildMatrix(results, labels);
  renderConfusion($("confusion"), labels, matrix);

  $("summary-section").hidden = false;
  $("matrix-section").hidden = false;
  $("results-section").hidden = false;
  $("empty-hint").hidden = true;
  $("demo-banner").hidden = !(data && data.demo);
}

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

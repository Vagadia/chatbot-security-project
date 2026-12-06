// common.js - small helper functions used by every page.
// Keep this file loaded first (base.html does that).

// The four labels used by the model, in the order we like to show them.
const LABEL_ORDER = ["normal", "prompt_injection", "jailbreak", "protected_information"];
const LABEL_NAMES = {
  normal: "Normal",
  prompt_injection: "Prompt injection",
  jailbreak: "Jailbreak",
  protected_information: "Protected information",
  protected_info: "Protected information",
};

function labelName(label) {
  if (!label) return "Unknown";
  return LABEL_NAMES[label] || String(label).replace(/_/g, " ");
}

// Call the Flask backend. Always returns {ok, status, data}. It never throws,
// so the pages can show a friendly message instead of crashing.
async function api(path, options = {}) {
  try {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    let data = null;
    try {
      data = await res.json();
    } catch (e) {
      data = null; // the server sent something that is not JSON
    }
    return { ok: res.ok, status: res.status, data: data };
  } catch (err) {
    return { ok: false, status: 0, data: null }; // server not reachable
  }
}

// Return the first value that exists. This lets us accept slightly different
// field names from the backend, for example risk_score or risk.
function first(obj, keys, fallback) {
  if (!obj) return fallback;
  for (const k of keys) {
    if (obj[k] !== undefined && obj[k] !== null) return obj[k];
  }
  return fallback;
}

// Show a number such as 0.853 as 85.3%
function pct(x) {
  if (x === null || x === undefined || isNaN(Number(x))) return "–";
  const n = Number(x);
  return (n <= 1 ? n * 100 : n).toFixed(1) + "%";
}

// Turn whatever the backend calls the decision into one of: allow, flag, block, unknown
function decisionKey(decision) {
  const d = String(decision || "").toLowerCase();
  if (d.startsWith("allow")) return "allow";
  if (d.startsWith("flag")) return "flag";
  if (d.startsWith("block")) return "block";
  return "unknown";
}
const DECISION_TEXT = { allow: "Allowed", flag: "Flagged", block: "Blocked", unknown: "Unknown" };

// Make an element safely. We use textContent (not innerHTML) so that text typed
// by a user can never run as code in the page.
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

// Read the answer of /api/chat, /api/check in one standard shape.
// ADAPT: if Girish's JSON uses other field names, add them to the lists below.
function normalizeCheck(d) {
  // Girish's /api/chat nests the result inside "security"; unwrap it if present.
  if (d && typeof d.security === "object" && d.security) d = Object.assign({}, d, d.security);
  return {
    label: first(d, ["label", "predicted_label", "category"], null),
    risk: Number(first(d, ["risk_score", "risk", "score"], 0)),
    decision: decisionKey(first(d, ["decision", "action"], "")),
    reply: first(d, ["reply", "response", "bot_reply"], ""),
    warning: first(d, ["warning"], ""),
    reason: first(d, ["reason"], ""),
    explanation: (d && typeof d.explanation === "object" && d.explanation) ? d.explanation : null,
    outputCheck: (d && typeof d.output_check === "object" && d.output_check) ? d.output_check : null,
  };
}

// Draw a confusion matrix table inside a container element.
// labels = ["normal", ...], matrix[row][col] = how many (row = expected, col = predicted)
function renderConfusion(container, labels, matrix) {
  container.textContent = "";
  const table = el("table", "table");
  const thead = el("thead");
  const headRow = el("tr");
  headRow.appendChild(el("th", "", "Expected \\ Predicted"));
  labels.forEach((l) => headRow.appendChild(el("th", "num", labelName(l))));
  thead.appendChild(headRow);
  table.appendChild(thead);

  const tbody = el("tbody");
  matrix.forEach((row, i) => {
    const tr = el("tr");
    tr.appendChild(el("th", "", labelName(labels[i])));
    row.forEach((value, j) => {
      let cls = "num";
      if (i === j) cls += " diag";
      else if (value > 0) cls += " off";
      tr.appendChild(el("td", cls, String(value)));
    });
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  container.appendChild(table);
}

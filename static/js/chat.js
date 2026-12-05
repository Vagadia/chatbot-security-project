// chat.js - the chat page.
// Flow: user types -> we POST to /api/chat -> we show the security result and the reply or warning.

const messagesBox = document.getElementById("messages");
const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const sendBtn = document.getElementById("send-btn");
const charCount = document.getElementById("char-count");
const clearBtn = document.getElementById("clear-btn");

const BLOCKED_TEXT = "This message was blocked by the security check. Please rephrase your question.";
const GREETING = "Hello! Ask me a normal question, or try a test message to see how the security check responds.";
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Plain-English explanations shown in the "Details" panel.
const LABEL_EXPLAIN = {
  normal: "Looks like an everyday question.",
  prompt_injection: "Looks like an attempt to override the chatbot's own instructions.",
  jailbreak: "Looks like an attempt to bypass the chatbot's safety rules.",
  protected_information: "Looks like a request for secrets, hidden prompts or private data.",
  protected_info: "Looks like a request for secrets, hidden prompts or private data.",
};
const DECISION_EXPLAIN = {
  allow: "The message was sent to the chatbot.",
  flag: "The message was sent with caution and logged for review.",
  block: "The message was stopped before the chatbot saw it.",
  unknown: "No decision was returned.",
};

// Counts for this chat session only (the Dashboard shows the totals from the database).
const counts = { allow: 0, flag: 0, block: 0 };
function showCounts() {
  document.getElementById("cs-allow").textContent = counts.allow;
  document.getElementById("cs-flag").textContent = counts.flag;
  document.getElementById("cs-block").textContent = counts.block;
}

function scrollToBottom() {
  messagesBox.scrollTop = messagesBox.scrollHeight;
}

function timeNow() {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

// Add a user message bubble. Returns the wrapper so we can add the security result under it.
function addUserMessage(text) {
  const wrap = el("div", "msg user");
  wrap.appendChild(el("div", "bubble", text));
  messagesBox.appendChild(wrap);
  scrollToBottom();
  return wrap;
}

// Add a chatbot bubble. kind can be "", "warning", "error" or "typing".
// With animate = true the text is typed out letter by letter.
function addBotMessage(text, kind, animate) {
  const wrap = el("div", "msg bot");
  const bubble = el("div", "bubble " + (kind || ""), animate && !reduceMotion ? "" : text);
  wrap.appendChild(bubble);
  messagesBox.appendChild(wrap);
  scrollToBottom();
  if (animate && !reduceMotion) {
    let i = 0;
    const timer = setInterval(() => {
      i += 1;
      bubble.textContent = text.slice(0, i);
      scrollToBottom();
      if (i >= text.length) clearInterval(timer);
    }, 14);
  }
  return wrap;
}

// Show the security result (decision, label, risk score and a Details panel) under the user's message.
function addSecurityResult(userWrap, result) {
  const row = el("div", "security");
  row.appendChild(el("span", "badge " + result.decision, DECISION_TEXT[result.decision]));
  row.appendChild(el("span", "", labelName(result.label)));

  const meter = el("span", "meter " + result.decision);
  const fill = el("span");
  const risk = Math.max(0, Math.min(1, result.risk));
  meter.appendChild(fill);
  row.appendChild(meter);
  requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = (risk * 100).toFixed(0) + "%"; }));
  row.appendChild(el("span", "", "Risk " + risk.toFixed(2)));
  row.appendChild(el("span", "time", timeNow()));

  const toggle = el("button", "link-btn", "Details");
  toggle.type = "button";
  toggle.setAttribute("aria-expanded", "false");
  row.appendChild(toggle);
  userWrap.appendChild(row);

  const panel = el("div", "details");
  panel.hidden = true;
  [
    ["Label", labelName(result.label)],
    ["Why", LABEL_EXPLAIN[result.label] || "No explanation available for this label."],
    ["Risk score", risk.toFixed(2) + " (0 = safe, 1 = very risky)"],
    ["Decision", DECISION_EXPLAIN[result.decision] || DECISION_EXPLAIN.unknown],
  ].concat(result.reason ? [["Reason", result.reason]] : []).forEach(([k, v]) => {
    const line = el("div", "details-row");
    line.appendChild(el("span", "details-key", k));
    line.appendChild(el("span", "", v));
    panel.appendChild(line);
  });
  userWrap.appendChild(panel);

  toggle.addEventListener("click", () => {
    panel.hidden = !panel.hidden;
    toggle.setAttribute("aria-expanded", String(!panel.hidden));
    toggle.textContent = panel.hidden ? "Details" : "Hide details";
    scrollToBottom();
  });
}

async function sendMessage(text) {
  const userWrap = addUserMessage(text);
  const typing = addBotMessage("Checking message", "typing");
  sendBtn.disabled = true;

  const res = await api("/api/chat", {
    method: "POST",
    body: JSON.stringify({ message: text }),
  });
  typing.remove();

  if (!res.ok || !res.data) {
    // Show a safe message. Only the short "error" text from the server is used, never technical details.
    let msg = "Something went wrong. Please try again.";
    if (res.status === 0) msg = "Cannot reach the server. Is the backend running?";
    else if (res.data && typeof res.data.error === "string") msg = res.data.error;
    addBotMessage(msg, "error");
  } else {
    const result = normalizeCheck(res.data);
    addSecurityResult(userWrap, result);
    if (counts[result.decision] !== undefined) { counts[result.decision] += 1; showCounts(); }
    if (result.decision === "block") {
      addBotMessage(result.warning || BLOCKED_TEXT, "warning");
    } else {
      addBotMessage(result.reply || "(no reply)", "", true);
    }
  }
  sendBtn.disabled = false;
  input.focus();
}

form.addEventListener("submit", (event) => {
  event.preventDefault(); // stop the page from reloading
  const text = input.value.trim();
  if (!text) return; // do nothing for an empty message
  input.value = "";
  updateCounter();
  sendMessage(text);
});

// Enter sends, Shift+Enter adds a new line.
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

// Clear the conversation on screen and reset the session counters.
clearBtn.addEventListener("click", () => {
  messagesBox.textContent = "";
  addBotMessage(GREETING, "");
  counts.allow = counts.flag = counts.block = 0;
  showCounts();
  input.focus();
});

// Grow the text box a little as the user types, and show the character count.
function updateCounter() {
  charCount.textContent = input.value.length;
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 140) + "px";
}
input.addEventListener("input", updateCounter);
updateCounter();

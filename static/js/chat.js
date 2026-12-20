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
  flag: "The message was sent with caution.",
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

// "Key words" row: the words that pushed the risk up or down (from /api/chat "explanation").
// Words come from the user's own message, so they are added with textContent only.
function addExplanation(panel, ex) {
  if (!ex || typeof ex !== "object") return;
  const line = el("div", "details-row");
  line.appendChild(el("span", "details-key", "Key words"));
  const box = el("span", "word-chips");
  const raised = Array.isArray(ex.raised) ? ex.raised : [];
  const lowered = Array.isArray(ex.lowered) ? ex.lowered : [];
  if (!ex.known_words) {
    box.appendChild(el("span", "", "The model knows none of these words, so it can only guess. Very short messages often get a cautious score."));
  } else {
    raised.forEach((w) => box.appendChild(el("span", "word-chip up", "▲ " + String(w.term))));
    lowered.forEach((w) => box.appendChild(el("span", "word-chip down", "▼ " + String(w.term))));
    if (!raised.length && !lowered.length) box.appendChild(el("span", "", "No single word stands out."));
  }
  line.appendChild(box);
  panel.appendChild(line);
  const note = el("div", "details-row");
  note.appendChild(el("span", "details-key", ""));
  note.appendChild(el("span", "muted small", "▲ raised the risk, ▼ lowered it. Based on the words the model learned."));
  panel.appendChild(note);
}

// "Report a mistake": lets the user tell us the check was wrong. Saved by /api/feedback for later retraining.
const FEEDBACK_CHOICES = [
  ["", "Choose..."],
  ["false_positive", "Should have been allowed"],
  ["false_negative", "Should have been blocked"],
  ["wrong_label:prompt_injection", "Wrong category: Prompt injection"],
  ["wrong_label:jailbreak", "Wrong category: Jailbreak"],
  ["wrong_label:protected_information", "Wrong category: Protected information"],
];
function addFeedbackControl(panel, text, result) {
  const line = el("div", "details-row feedback-row");
  line.appendChild(el("span", "details-key", "Mistake?"));
  const holder = el("span", "feedback-box");
  const select = el("select");
  select.setAttribute("aria-label", "Report a mistake");
  FEEDBACK_CHOICES.forEach(([value, label]) => {
    const option = el("option", "", label);
    option.value = value;
    select.appendChild(option);
  });
  const send = el("button", "link-btn", "Send");
  send.type = "button";
  const status = el("span", "muted small", "");
  send.addEventListener("click", async () => {
    if (!select.value) { status.textContent = "Pick an option first."; return; }
    const [kind, correct] = select.value.split(":");
    send.disabled = true;
    const res = await api("/api/feedback", {
      method: "POST",
      body: JSON.stringify({
        message: text,
        predicted_label: result.label,
        decision: result.decision,
        kind: kind,
        correct_label: correct || (kind === "false_positive" ? "normal" : ""),
      }),
    });
    if (res.ok) { status.textContent = "Thanks, saved."; select.disabled = true; }
    else { status.textContent = (res.data && typeof res.data.error === "string") ? res.data.error : "Could not save. Try again."; send.disabled = false; }
  });
  holder.appendChild(select);
  holder.appendChild(send);
  holder.appendChild(status);
  line.appendChild(holder);
  panel.appendChild(line);
}

// Show the security result (decision, label, risk score and a Details panel) under the user's message.
function addSecurityResult(userWrap, result, text) {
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
  addExplanation(panel, result.explanation);
  if (document.querySelector(".chat-shell").dataset.feedback === "1") addFeedbackControl(panel, text, result);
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
    addSecurityResult(userWrap, result, text);
    if (counts[result.decision] !== undefined) { counts[result.decision] += 1; showCounts(); }
    if (result.decision === "block") {
      addBotMessage(result.warning || BLOCKED_TEXT, "warning");
    } else {
      const botWrap = addBotMessage(result.reply || "(no reply)", "", true);
      if (result.outputCheck && result.outputCheck.ok === false) {
        botWrap.appendChild(el("div", "muted small", "The output check removed or withheld part of this reply."));
      }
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

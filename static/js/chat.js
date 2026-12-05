// chat.js - the chat page.
// Flow: user types -> we POST to /api/chat -> we show the security result and the reply or warning.

const messagesBox = document.getElementById("messages");
const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const sendBtn = document.getElementById("send-btn");
const charCount = document.getElementById("char-count");

const BLOCKED_TEXT = "This message was blocked by the security check. Please rephrase your question.";

function scrollToBottom() {
  messagesBox.scrollTop = messagesBox.scrollHeight;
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
function addBotMessage(text, kind) {
  const wrap = el("div", "msg bot");
  wrap.appendChild(el("div", "bubble " + (kind || ""), text));
  messagesBox.appendChild(wrap);
  scrollToBottom();
  return wrap;
}

// Show the security result (decision, label and risk score) under the user's message.
function addSecurityResult(userWrap, result) {
  const row = el("div", "security");
  row.appendChild(el("span", "badge " + result.decision, DECISION_TEXT[result.decision]));
  row.appendChild(el("span", "", labelName(result.label)));

  const meter = el("span", "meter " + result.decision);
  const fill = el("span");
  const risk = Math.max(0, Math.min(1, result.risk));
  fill.style.width = (risk * 100).toFixed(0) + "%";
  meter.appendChild(fill);
  row.appendChild(meter);
  row.appendChild(el("span", "", "Risk " + risk.toFixed(2)));

  if (result.decision === "flag") {
    row.appendChild(el("span", "", "Answered with caution"));
  }
  userWrap.appendChild(row);
}

async function sendMessage(text) {
  const userWrap = addUserMessage(text);
  const typing = addBotMessage("Checking message...", "typing");
  sendBtn.disabled = true;

  const res = await api("/api/chat", {
    method: "POST",
    body: JSON.stringify({ message: text }),
  });
  typing.remove();

  if (!res.ok || !res.data) {
    // Show a safe message. Only the short "error" text from the server is used, never technical details.
    let text = "Something went wrong. Please try again.";
    if (res.status === 0) text = "Cannot reach the server. Is the backend running?";
    else if (res.data && typeof res.data.error === "string") text = res.data.error;
    addBotMessage(text, "error");
  } else {
    const result = normalizeCheck(res.data);
    addSecurityResult(userWrap, result);
    if (result.decision === "block") {
      addBotMessage(result.warning || BLOCKED_TEXT, "warning");
    } else {
      addBotMessage(result.reply || "(no reply)", "");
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

// Grow the text box a little as the user types, and show the character count.
function updateCounter() {
  charCount.textContent = input.value.length;
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 140) + "px";
}
input.addEventListener("input", updateCounter);
updateCounter();

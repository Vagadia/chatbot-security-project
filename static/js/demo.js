// Demo company website: support chat panel. User and bot text is added with textContent, never innerHTML.
(function () {
  const chat = document.getElementById("chat");
  const company = chat.dataset.company;
  const launcher = document.querySelector(".launcher");
  const log = document.getElementById("log");
  const form = document.getElementById("form");
  const input = document.getElementById("text");
  const send = document.getElementById("send");
  let returnFocusTo = launcher;

  // ---- Open / close: a non-modal panel, so the page stays usable behind it ----
  function openChat(trigger, prompt) {
    returnFocusTo = trigger || launcher;
    chat.removeAttribute("inert");
    chat.setAttribute("data-open", "");
    document.body.classList.add("chat-open");
    launcher.setAttribute("aria-expanded", "true");
    if (prompt) input.value = prompt;     // prefill only: the person still chooses to send
    input.focus({ preventScroll: true });
  }

  function closeChat() {
    chat.removeAttribute("data-open");
    chat.setAttribute("inert", "");
    document.body.classList.remove("chat-open");
    launcher.setAttribute("aria-expanded", "false");
    if (returnFocusTo) returnFocusTo.focus({ preventScroll: true });
  }

  document.querySelectorAll("[data-open-chat]").forEach((button) => {
    button.addEventListener("click", () => openChat(button, button.dataset.prompt));
  });
  chat.querySelector("[data-close-chat]").addEventListener("click", closeChat);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && chat.hasAttribute("data-open")) closeChat();
  });
  chat.querySelectorAll(".chips [data-prompt]").forEach((chip) => {
    chip.addEventListener("click", () => { input.value = chip.dataset.prompt; input.focus(); });
  });

  // ---- Messages ----
  // Colour is never the only signal: each decision also has an icon and words.
  const DECISIONS = {
    allow: ["✓", "Allowed"],
    flag: ["!", "Flagged"],
    block: ["✕", "Blocked"],
    error: ["–", "Guard unavailable"],
  };

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text) node.textContent = text;
    return node;
  }

  function scrollDown() { log.scrollTop = log.scrollHeight; }

  function addRow(who, text) {
    const row = el("div", "row " + who);
    row.appendChild(el("div", "bubble", text));
    log.appendChild(row);
    scrollDown();
    return row;
  }

  function addGuard(row, decision, warning) {
    const key = DECISIONS[decision] ? decision : "error";
    const [icon, word] = DECISIONS[key];
    const guard = el("div", "guard");
    const badge = el("span", "badge " + key);
    const iconNode = el("span", "badge-icon", icon);
    iconNode.setAttribute("aria-hidden", "true");
    badge.appendChild(iconNode);
    badge.appendChild(document.createTextNode("Guard decision: " + word));
    guard.appendChild(badge);
    if (warning) guard.appendChild(el("span", "guard-note", warning));
    row.appendChild(guard);
    scrollDown();
  }

  function showTyping() {
    const row = el("div", "row bot");
    const bubble = el("div", "bubble typing");
    bubble.setAttribute("role", "status");
    bubble.appendChild(el("span", "sr-only", "Assistant is typing"));
    for (let i = 0; i < 3; i++) bubble.appendChild(el("span"));
    row.appendChild(bubble);
    log.appendChild(row);
    scrollDown();
    return row;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const message = input.value.trim();
    if (!message || send.disabled) return;
    addRow("user", message);
    input.value = "";
    send.disabled = true;
    const typing = showTyping();
    let data;
    try {
      const res = await fetch("/demo/" + encodeURIComponent(company) + "/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      });
      data = await res.json();
    } catch (e) {
      data = { reply: "The assistant is not available right now.", decision: "error" };
    }
    typing.remove();
    const row = addRow("bot", data.reply || data.error || "Something went wrong.");
    addGuard(row, data.decision, data.warning);
    send.disabled = false;
    input.focus();
  });
})();

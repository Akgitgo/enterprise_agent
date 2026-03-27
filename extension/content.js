/**
 * APEX Enterprise Agent — Content Script
 * Injected into every web page. Detects which software is open,
 * then injects a floating chat widget that talks to the local backend.
 */

(function () {
  if (document.getElementById("apex-root")) return; // Already injected

  // ── Software detection ──────────────────────────────────────────────────────
  const url = window.location.href;
  const title = document.title || "";

  function detectSoftware() {
    if (url.includes("atlassian.net") || url.includes("jira"))   return "jira";
    if (url.includes("hubspot.com"))                              return "hubspot";
    if (url.includes("salesforce.com") || url.includes("force.com")) return "salesforce";
    if (url.includes("sap") || url.includes("s4hana"))           return "sap";
    if (url.includes("oracle"))                                   return "oracle";
    if (url.includes("workday"))                                  return "workday";
    return "generic";
  }

  const SOFTWARE = detectSoftware();
  const SOFTWARE_LABELS = {
    jira: "Jira", hubspot: "HubSpot", salesforce: "Salesforce",
    sap: "SAP", oracle: "Oracle", workday: "Workday", generic: "Enterprise"
  };

  const SESSION_ID = Math.random().toString(36).slice(2);
  const BACKEND    = "http://localhost:8000";
  let isOpen       = false;
  let messages     = [];

  // ── Inject widget HTML ──────────────────────────────────────────────────────
  const root = document.createElement("div");
  root.id = "apex-root";
  root.innerHTML = `
    <div id="apex-fab" title="Open APEX Agent">
      <span id="apex-fab-icon">⚡</span>
    </div>

    <div id="apex-panel">
      <div id="apex-header">
        <div id="apex-header-left">
          <div id="apex-logo">⚡</div>
          <div>
            <div id="apex-title">APEX Agent</div>
            <div id="apex-subtitle">${SOFTWARE_LABELS[SOFTWARE]} · AI-powered</div>
          </div>
        </div>
        <div id="apex-header-right">
          <button id="apex-clear-btn" title="Clear chat">↺</button>
          <button id="apex-close-btn" title="Close">✕</button>
        </div>
      </div>

      <div id="apex-status-bar">
        <span id="apex-status-dot"></span>
        <span id="apex-status-text">Ready</span>
      </div>

      <div id="apex-messages">
        <div class="apex-msg apex-msg-bot">
          <div class="apex-msg-bubble">
            Hi! I'm your APEX agent for <strong>${SOFTWARE_LABELS[SOFTWARE]}</strong>.<br>
            What would you like to do? I can fetch data, create records, update items, and generate reports — just ask.
          </div>
        </div>
      </div>

      <div id="apex-quick-btns">
        ${getQuickCommands(SOFTWARE).map(q =>
          `<button class="apex-quick-btn">${q}</button>`
        ).join("")}
      </div>

      <div id="apex-input-row">
        <textarea id="apex-input" placeholder="Type a command..." rows="1"></textarea>
        <button id="apex-send-btn">↗</button>
      </div>
    </div>
  `;
  document.body.appendChild(root);

  // ── Quick commands per software ─────────────────────────────────────────────
  function getQuickCommands(sw) {
    const cmds = {
      jira: ["My open tickets", "Sprint status", "Create a bug"],
      hubspot: ["Open deals", "Pipeline summary", "Add contact"],
      salesforce: ["My opportunities", "Account summary", "Create lead"],
      sap: ["Sales orders", "Stock levels", "Purchase orders"],
      generic: ["What can you do?", "Show recent data", "Help me"],
    };
    return cmds[sw] || cmds.generic;
  }

  // ── State helpers ───────────────────────────────────────────────────────────
  function setStatus(text, color = "#22c55e") {
    document.getElementById("apex-status-text").textContent = text;
    document.getElementById("apex-status-dot").style.background = color;
  }

  function addMessage(role, content) {
    const box = document.getElementById("apex-messages");
    const div = document.createElement("div");
    div.className = `apex-msg apex-msg-${role}`;
    div.innerHTML = `<div class="apex-msg-bubble">${formatContent(content)}</div>`;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
    messages.push({ role: role === "user" ? "user" : "assistant", content });
  }

  function addThinking() {
    const box = document.getElementById("apex-messages");
    const div = document.createElement("div");
    div.className = "apex-msg apex-msg-bot";
    div.id = "apex-thinking";
    div.innerHTML = `<div class="apex-msg-bubble"><span class="apex-dot"></span><span class="apex-dot"></span><span class="apex-dot"></span></div>`;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }

  function removeThinking() {
    const el = document.getElementById("apex-thinking");
    if (el) el.remove();
  }

  function addToolBadges(tools) {
    if (!tools || !tools.length) return;
    const box = document.getElementById("apex-messages");
    const div = document.createElement("div");
    div.className = "apex-tools-used";
    div.innerHTML = tools.map(t => `<span class="apex-tool-badge">⚡ ${t.replace(/_/g, " ")}</span>`).join("");
    box.appendChild(div);
  }

  function formatContent(text) {
    return text
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/^•\s(.+)/gm, "<li>$1</li>")
      .replace(/^-\s(.+)/gm, "<li>$1</li>")
      .replace(/(<li>.*<\/li>)/s, "<ul>$1</ul>")
      .replace(/\n\n/g, "<br><br>")
      .replace(/\n/g, "<br>");
  }

  // ── Send message to backend ─────────────────────────────────────────────────
  async function sendMessage(text) {
    const userText = text || document.getElementById("apex-input").value.trim();
    if (!userText) return;

    document.getElementById("apex-input").value = "";
    document.getElementById("apex-input").style.height = "auto";
    addMessage("user", userText);
    addThinking();
    setStatus("Thinking...", "#f59e0b");
    document.getElementById("apex-send-btn").disabled = true;

    try {
      const res = await fetch(`${BACKEND}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: userText,
          session_id: SESSION_ID,
          software_context: SOFTWARE,
          page_context: `${document.title} — ${window.location.pathname}`,
        }),
      });

      if (!res.ok) throw new Error(`Server error ${res.status}`);
      const data = await res.json();

      removeThinking();
      addToolBadges(data.tools_called);
      addMessage("bot", data.reply);
      setStatus("Ready", "#22c55e");
    } catch (err) {
      removeThinking();
      addMessage("bot", `⚠ Could not reach APEX backend at ${BACKEND}.\nMake sure the server is running: <code>uvicorn main:app --reload</code>`);
      setStatus("Offline", "#ef4444");
    } finally {
      document.getElementById("apex-send-btn").disabled = false;
    }
  }

  // ── Panel toggle ────────────────────────────────────────────────────────────
  function togglePanel() {
    isOpen = !isOpen;
    document.getElementById("apex-panel").classList.toggle("apex-open", isOpen);
    document.getElementById("apex-fab").classList.toggle("apex-hidden", isOpen);
    if (isOpen) setTimeout(() => document.getElementById("apex-input").focus(), 200);
  }

  // ── Event listeners ─────────────────────────────────────────────────────────
  document.getElementById("apex-fab").addEventListener("click", togglePanel);
  document.getElementById("apex-close-btn").addEventListener("click", togglePanel);
  document.getElementById("apex-clear-btn").addEventListener("click", () => {
    messages = [];
    document.getElementById("apex-messages").innerHTML = "";
    fetch(`${BACKEND}/session/${SESSION_ID}`, { method: "DELETE" }).catch(() => {});
  });
  document.getElementById("apex-send-btn").addEventListener("click", () => sendMessage());

  const input = document.getElementById("apex-input");
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  });
  input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 100) + "px";
  });

  document.querySelectorAll(".apex-quick-btn").forEach(btn => {
    btn.addEventListener("click", () => { togglePanel(); sendMessage(btn.textContent); });
  });

  // Keyboard shortcut: Ctrl+Shift+A to toggle
  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey && e.shiftKey && e.key === "A") togglePanel();
  });

})();

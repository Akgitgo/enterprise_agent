# ⚡ APEX Enterprise Agent

> An AI agent that sits on top of ANY enterprise web software.
> Zero per-query AI cost. Your model, your data, your infrastructure.

---

## What it does

APEX is a floating chat widget (Chrome Extension) that injects itself into any enterprise web app — SAP, Salesforce, HubSpot, Jira, Oracle — and lets users execute tasks by typing prompts. The AI reasoning runs on **your own LLM** (free), and the agent calls the software's REST APIs directly.

**Cost: $0/month for AI inference.**

---

## Architecture

```
Browser (Chrome Extension)
    ↓  HTTPS
FastAPI Backend (localhost:8000)
    ↓  ReAct agent loop
Your LLM (Ollama / Groq / HuggingFace)
    ↓  Tool calls
Enterprise APIs (HubSpot / Jira / SAP / Salesforce)
```

---

## 1. Backend Setup

### Install Python dependencies
```bash
cd backend
pip install -r requirements.txt
```

### Choose your FREE LLM

**Option A — Ollama (best for dev, 100% local, zero internet)**
```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Pull a model (choose one)
ollama pull llama3.1:8b          # 4.7GB — fast, great quality
ollama pull mistral:7b           # 4.1GB — also excellent
ollama pull llama3.1:70b         # 40GB  — GPT-4 quality (needs 64GB RAM)

# Start Ollama (runs as background service)
ollama serve
```

**Option B — Groq (free tier: 14,400 req/day, cloud, very fast)**
```bash
# 1. Sign up at https://console.groq.com
# 2. Create an API key
# 3. Set in .env: APEX_LLM_BACKEND=groq, GROQ_API_KEY=your_key
```

**Option C — Hugging Face (free tier)**
```bash
# 1. Sign up at https://huggingface.co
# 2. Create an access token
# 3. Set in .env: APEX_LLM_BACKEND=hf, HF_API_KEY=your_token
```

### Configure credentials
```bash
cp .env.example .env
# Edit .env with your API keys
```

### Start the server
```bash
uvicorn main:app --reload --port 8000
```

Verify it works:
```
curl http://localhost:8000/health
```

---

## 2. Chrome Extension Setup

1. Open Chrome → `chrome://extensions/`
2. Enable **Developer mode** (top right toggle)
3. Click **Load unpacked**
4. Select the `extension/` folder
5. The APEX icon appears in your Chrome toolbar

---

## 3. Adding API credentials

Edit your `.env` file:

| Software | What you need |
|---|---|
| **HubSpot** | Private App Token (Settings → Integrations → Private Apps) |
| **Jira** | API Token from id.atlassian.com/manage-profile/security |
| **SAP** | S/4HANA URL + username/password (OData must be enabled) |
| **Salesforce** | Connected App access token |

---

## 4. Using the agent

1. Go to any supported web app (HubSpot, Jira, SAP, etc.)
2. Click the **⚡ APEX** button (bottom-right corner), or press `Ctrl+Shift+A`
3. Type natural language commands:
   - *"Show me all open deals over $50,000"*
   - *"Create a bug ticket for the login issue, high priority"*
   - *"What's the stock level for material 1000123?"*
   - *"Give me a sprint summary for board 42"*

---

## 5. Adding new software integrations

Create a new folder under `backend/tools/`:

```python
# backend/tools/mysoftware/__init__.py

from tools.registry import BaseTool

class MyTool(BaseTool):
    name = "mysoftware_do_thing"
    description = "Does a thing in MySoftware"
    software = "mysoftware"    # matches detected software in content.js
    parameters = {
        "param1": {"type": "string", "description": "...", "required": True}
    }

    async def execute(self, param1: str):
        # Call your software's API here
        return f"Done: {param1}"

TOOLS = [MyTool]
```

That's it — the registry auto-discovers it. Add the software detection to `extension/content.js` in the `detectSoftware()` function.

---

## 6. Fine-tuning (make it even smarter)

Train on your own domain data to make APEX outperform GPT-4 on your specific workflows:

```bash
# Install fine-tuning tools
pip install unsloth trl datasets

# Generate training data from real user sessions
# (logs saved in backend/memory/)

# Fine-tune Llama 3.1 8B on your SAP / CRM workflows
python finetune.py --model llama3.1:8b --data training_data.jsonl
```

A fine-tuned 8B model on domain data consistently beats GPT-4 on that narrow task.

---

## File structure

```
enterprise-agent/
├── backend/
│   ├── main.py              # FastAPI server
│   ├── agent.py             # ReAct agent loop + LLM routing
│   ├── requirements.txt
│   ├── .env.example
│   └── tools/
│       ├── registry.py      # Auto-discovery + BaseTool class
│       ├── hubspot/         # HubSpot CRM connector
│       │   └── __init__.py
│       ├── jira/            # Atlassian Jira connector
│       │   └── __init__.py
│       └── sap/             # SAP OData connector
│           └── __init__.py
└── extension/
    ├── manifest.json        # Chrome extension config
    ├── content.js           # Injected widget logic
    └── widget.css           # Widget styles
```

---

## Roadmap

- [ ] **v1.0** — Local agent + Chrome extension (this repo)
- [ ] **v1.1** — Persistent memory (SQLite / Redis)
- [ ] **v1.2** — Voice input + TTS output
- [ ] **v1.3** — Analytics dashboard tab
- [ ] **v2.0** — Multi-tenant SaaS with login, team sharing
- [ ] **v2.1** — Fine-tuned domain model per industry vertical
- [ ] **v3.0** — Electron desktop app (works on non-browser software)

---

## License

MIT — build freely, sell freely.

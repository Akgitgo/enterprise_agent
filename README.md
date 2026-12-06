# APEX Enterprise Agent

> Floating AI agent Chrome Extension that sits on top of enterprise web software using your own free LLM.

![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688)
![Chrome Extension](https://img.shields.io/badge/UI-Chrome%20Extension-blue)
![LLM](https://img.shields.io/badge/LLM-Ollama%20%7C%20Groq%20%7C%20HF-purple)

## Overview

APEX is a floating chat widget (Chrome Extension) that injects into enterprise web applications—such as SAP, Salesforce, HubSpot, Jira, and Oracle—and lets users execute tasks via natural language prompts. AI reasoning runs on your own LLM (Ollama, Groq, or HuggingFace) with zero per-query inference cost.

## Key Features

- **Universal Overlay:** Chrome Extension chat widget for enterprise web apps
- **ReAct Agent Loop:** FastAPI backend executing tool calls against enterprise REST APIs
- **Zero-Cost Inference:** Supports local Ollama, Groq, or HuggingFace models

## Tech Stack

- **Frontend:** Chrome Extension (JavaScript/HTML/CSS)
- **Backend:** FastAPI, Python
- **LLMs:** Ollama, Groq, HuggingFace
- **Integrations:** HubSpot, Jira, SAP, Salesforce REST APIs

## Architecture / Workflow

```text
Browser (Chrome Extension)
    ↓  HTTPS
FastAPI Backend (localhost:8000)
    ↓  ReAct agent loop
Your LLM (Ollama / Groq / HuggingFace)
    ↓  Tool calls
Enterprise APIs (HubSpot / Jira / SAP / Salesforce)
```

## Installation & Setup

```bash
cd backend
pip install -r requirements.txt
```

## Environment Variables

Copy `.env.example` to `.env` and configure your chosen LLM provider (Ollama, Groq, or HuggingFace) and enterprise API credentials.

## Roadmap

- [ ] Additional enterprise connector presets

## License & Contributing

Contributions and issues are welcome via pull requests.

"""
APEX Enterprise AI Agent — Backend Server
Run with: uvicorn main:app --reload --port 8000
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import json
import logging

from agent import AgentLoop
from tools.registry import TOOL_REGISTRY

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("apex")

app = FastAPI(title="APEX Enterprise Agent API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # Chrome extension + local dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Request / Response models ──────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    software_context: Optional[str] = None   # "sap" | "salesforce" | "hubspot" | "jira"
    page_context: Optional[str] = None        # Current page URL / title from extension

class ChatResponse(BaseModel):
    reply: str
    tools_called: list[str] = []
    steps: list[dict] = []
    session_id: str

class ToolListResponse(BaseModel):
    tools: list[dict]

# ── Session memory (in-process; swap with Redis for production) ───────────────
sessions: dict[str, list[dict]] = {}

# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "online", "model": "see /config", "tools": len(TOOL_REGISTRY)}


@app.get("/tools", response_model=ToolListResponse)
async def list_tools():
    return {"tools": [
        {"name": t.name, "description": t.description, "software": t.software}
        for t in TOOL_REGISTRY.values()
    ]}


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    history = sessions.get(req.session_id, [])

    # Inject page context into user message if provided by extension
    user_message = req.message
    if req.page_context:
        user_message = f"[User is on: {req.page_context}]\n{req.message}"

    history.append({"role": "user", "content": user_message})

    try:
        agent = AgentLoop(
            software_context=req.software_context,
            session_id=req.session_id,
        )
        result = await agent.run(history)
    except Exception as e:
        logger.error(f"Agent error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    history.append({"role": "assistant", "content": result["reply"]})
    sessions[req.session_id] = history[-20:]   # Keep last 20 turns

    return ChatResponse(
        reply=result["reply"],
        tools_called=result.get("tools_called", []),
        steps=result.get("steps", []),
        session_id=req.session_id,
    )


@app.delete("/session/{session_id}")
async def clear_session(session_id: str):
    sessions.pop(session_id, None)
    return {"cleared": session_id}

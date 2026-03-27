"""
APEX Agent Loop
Implements a ReAct-style (Reason → Act → Observe) agent using any local or free LLM.

Supported LLM backends (set APEX_LLM_BACKEND in .env):
  - "ollama"   → runs Llama 3 / Mistral locally for FREE (recommended for dev)
  - "groq"     → Groq free API: 14,400 req/day, extremely fast
  - "hf"       → Hugging Face Inference API free tier
  - "openai"   → OpenAI (fallback; costs money)
"""

import os
import json
import re
import httpx
import logging
from typing import Optional
from dotenv import load_dotenv

from tools.registry import TOOL_REGISTRY, get_tools_for_context

load_dotenv()

logger = logging.getLogger("apex.agent")

LLM_BACKEND  = os.getenv("APEX_LLM_BACKEND", "ollama")   # default: free local
OLLAMA_URL   = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL   = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
HF_API_KEY   = os.getenv("HF_API_KEY", "")
HF_MODEL     = os.getenv("HF_MODEL", "meta-llama/Llama-3.1-8B-Instruct")
OPENAI_KEY   = os.getenv("OPENAI_API_KEY", "")
MAX_STEPS    = int(os.getenv("APEX_MAX_STEPS", "6"))


SYSTEM_PROMPT = """You are APEX, an enterprise AI agent. You help users interact with business software — SAP, Salesforce, HubSpot, Jira, Oracle — via natural language.

You have access to tools. Use them whenever the user needs real data or wants to take an action.

TOOL CALLING FORMAT — respond with EXACTLY this JSON when you want to call a tool:
```tool
{
  "tool": "<tool_name>",
  "args": { "<param>": "<value>" }
}
```

After the tool returns a result, incorporate it into your final answer.
If no tool is needed, just reply naturally.

Rules:
- Always use tools for data — never fabricate records, numbers, or names
- Be concise and business-focused
- After completing a task, suggest the next logical action
- If a tool fails, explain what happened and offer alternatives
"""


class AgentLoop:
    def __init__(self, software_context: Optional[str] = None, session_id: str = "default"):
        self.software_context = software_context
        self.session_id = session_id
        self.available_tools = get_tools_for_context(software_context)

    # ── LLM call (routes to chosen backend) ───────────────────────────────────

    async def call_llm(self, messages: list[dict]) -> str:
        if LLM_BACKEND == "ollama":
            return await self._call_ollama(messages)
        elif LLM_BACKEND == "groq":
            return await self._call_groq(messages)
        elif LLM_BACKEND == "hf":
            return await self._call_hf(messages)
        elif LLM_BACKEND == "openai":
            return await self._call_openai(messages)
        else:
            raise ValueError(f"Unknown backend: {LLM_BACKEND}")

    async def _call_ollama(self, messages: list[dict]) -> str:
        """Ollama — runs 100% locally, completely free."""
        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.post(f"{OLLAMA_URL}/api/chat", json={
                "model": OLLAMA_MODEL,
                "messages": messages,
                "stream": False,
                "options": {"temperature": 0.1}
            })
            r.raise_for_status()
            return r.json()["message"]["content"]

    async def _call_groq(self, messages: list[dict]) -> str:
        """Groq — free tier: 14,400 req/day, ~500 tokens/s."""
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                json={"model": GROQ_MODEL, "messages": messages, "temperature": 0.1, "max_tokens": 1024}
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]

    async def _call_hf(self, messages: list[dict]) -> str:
        """Hugging Face Inference API — free tier."""
        prompt = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages) + "\nASSISTANT:"
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(
                f"https://api-inference.huggingface.co/models/{HF_MODEL}",
                headers={"Authorization": f"Bearer {HF_API_KEY}"},
                json={"inputs": prompt, "parameters": {"max_new_tokens": 1024, "temperature": 0.1}}
            )
            r.raise_for_status()
            data = r.json()
            if isinstance(data, list):
                return data[0].get("generated_text", "").split("ASSISTANT:")[-1].strip()
            return str(data)

    async def _call_openai(self, messages: list[dict]) -> str:
        """OpenAI — fallback, costs money."""
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENAI_KEY}"},
                json={"model": "gpt-4o-mini", "messages": messages, "temperature": 0.1}
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]

    # ── Tool parsing ───────────────────────────────────────────────────────────

    def extract_tool_call(self, text: str) -> Optional[dict]:
        """Extract JSON tool call from LLM response."""
        pattern = r"```tool\s*(\{.*?\})\s*```"
        match = re.search(pattern, text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        # Fallback: try bare JSON with "tool" key
        json_pattern = r'\{\s*"tool"\s*:\s*"[^"]+"\s*,\s*"args"\s*:\s*\{.*?\}\s*\}'
        match = re.search(json_pattern, text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        return None

    def build_tools_context(self) -> str:
        if not self.available_tools:
            return "No tools available for this context."
        lines = ["Available tools:\n"]
        for name, tool in self.available_tools.items():
            params = ", ".join(
                f"{k}: {v.get('type','any')}{'?' if not v.get('required', True) else ''}"
                for k, v in tool.parameters.items()
            )
            lines.append(f"  {name}({params}) — {tool.description}")
        return "\n".join(lines)

    # ── Main agent loop ────────────────────────────────────────────────────────

    async def run(self, history: list[dict]) -> dict:
        steps = []
        tools_called = []

        # Build system message with available tools
        system = SYSTEM_PROMPT + "\n\n" + self.build_tools_context()
        messages = [{"role": "system", "content": system}] + history

        for step in range(MAX_STEPS):
            logger.info(f"[{self.session_id}] Step {step + 1}/{MAX_STEPS}")

            raw_response = await self.call_llm(messages)
            logger.info(f"[{self.session_id}] LLM response: {raw_response[:200]}...")

            tool_call = self.extract_tool_call(raw_response)

            # No tool call → final answer
            if not tool_call:
                steps.append({"step": step + 1, "type": "final", "content": raw_response})
                return {
                    "reply": raw_response.strip(),
                    "tools_called": tools_called,
                    "steps": steps,
                }

            # Execute tool
            tool_name = tool_call.get("tool", "")
            tool_args = tool_call.get("args", {})

            steps.append({"step": step + 1, "type": "tool_call", "tool": tool_name, "args": tool_args})
            logger.info(f"[{self.session_id}] Calling tool: {tool_name}({tool_args})")

            if tool_name not in self.available_tools:
                observation = f"ERROR: Tool '{tool_name}' not found. Available: {list(self.available_tools.keys())}"
            else:
                try:
                    tool = self.available_tools[tool_name]
                    observation = await tool.execute(**tool_args)
                    tools_called.append(tool_name)
                except Exception as e:
                    observation = f"ERROR executing {tool_name}: {str(e)}"
                    logger.error(f"Tool error: {e}")

            steps.append({"step": step + 1, "type": "observation", "content": str(observation)})

            # Feed observation back to LLM
            messages.append({"role": "assistant", "content": raw_response})
            messages.append({"role": "user", "content": f"Tool result:\n{observation}\n\nNow give the final response to the user."})

        return {
            "reply": "I reached the maximum number of reasoning steps. Please try a simpler request.",
            "tools_called": tools_called,
            "steps": steps,
        }



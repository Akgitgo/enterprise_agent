"""
Tool registry — pluggable connectors for enterprise software.
Each tool is a class with:
  - name, description, software (which platform it belongs to)
  - parameters dict describing expected args
  - async execute(**kwargs) method that calls the real API
"""

from abc import ABC, abstractmethod
from typing import Any, Optional
import importlib
import os


class BaseTool(ABC):
    name: str = ""
    description: str = ""
    software: str = "generic"   # "sap" | "salesforce" | "hubspot" | "jira" | "generic"
    parameters: dict = {}

    @abstractmethod
    async def execute(self, **kwargs) -> Any:
        pass

    def __repr__(self):
        return f"<Tool: {self.name} [{self.software}]>"


# ── Auto-discover all tools from subdirectories ────────────────────────────────

def _discover_tools() -> dict[str, BaseTool]:
    registry: dict[str, BaseTool] = {}
    tools_dir = os.path.dirname(__file__)

    for folder in os.listdir(tools_dir):
        folder_path = os.path.join(tools_dir, folder)
        if not os.path.isdir(folder_path):
            continue
        init = os.path.join(folder_path, "__init__.py")
        if not os.path.exists(init):
            continue
        try:
            module = importlib.import_module(f"tools.{folder}")
            if hasattr(module, "TOOLS"):
                for tool_cls in module.TOOLS:
                    instance = tool_cls()
                    registry[instance.name] = instance
        except Exception as e:
            print(f"[registry] Failed to load tools from {folder}: {e}")

    return registry


TOOL_REGISTRY: dict[str, BaseTool] = _discover_tools()


def get_tools_for_context(software_context: Optional[str]) -> dict[str, BaseTool]:
    """Return tools relevant to the current software context."""
    if not software_context:
        return TOOL_REGISTRY
    return {
        name: tool for name, tool in TOOL_REGISTRY.items()
        if tool.software in ("generic", software_context)
    }

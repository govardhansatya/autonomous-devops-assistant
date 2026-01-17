from __future__ import annotations

from typing import Callable, Dict


class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, Callable[..., str]] = {}

    def register(self, name: str, fn: Callable[..., str]):
        self._tools[name] = fn

    def call(self, name: str, *args, **kwargs) -> str:
        if name not in self._tools:
            raise KeyError(f"tool {name} not found")
        return self._tools[name](*args, **kwargs)


def to_gemini_function_declaration(tool) -> dict:
    """
    Convert an MCP Tool spec to a Gemini-compatible function declaration.
    """
    input_schema = getattr(tool, "input_schema", None) or {"type": "object", "properties": {}}
    if input_schema.get("type") != "object":
        input_schema = {"type": "object", "properties": {"value": input_schema}}
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": getattr(tool, "description", "") or "",
            "parameters": input_schema,
        },
    }

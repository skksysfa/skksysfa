from __future__ import annotations

from typing import Any

from src.exceptions import UnsupportedToolActionError
from src.tools.base import BaseTool


class ToolRegistry:
    """FR-04 execution surface: resolves tool names and validates supported actions."""

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def get_tool(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def execute(self, tool_name: str, action: str, params: dict[str, Any]) -> dict[str, Any]:
        tool = self._tools.get(tool_name)
        if tool is None:
            raise UnsupportedToolActionError(f"Unknown tool '{tool_name}'")
        if action not in tool.supported_actions():
            raise UnsupportedToolActionError(
                f"Tool '{tool_name}' does not support action '{action}'"
            )
        return tool.execute(action, params)

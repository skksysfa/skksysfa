from __future__ import annotations

from typing import Any

from src.exceptions import ToolExecutionError, UnsupportedToolActionError
from src.tools.base import BaseTool


class TeamsTool(BaseTool):
    """Mock Teams/Email-like adapter: send_notification."""

    name = "teams"

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    def supported_actions(self) -> set[str]:
        return {"send_notification"}

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        if action != "send_notification":
            raise UnsupportedToolActionError(f"TeamsTool does not support action '{action}'")
        return self.send_notification(**params)

    def send_notification(self, channel: str, message: str) -> dict[str, Any]:
        if not channel or not str(channel).strip():
            raise ToolExecutionError("channel is a required field for send_notification")
        if not message or not str(message).strip():
            raise ToolExecutionError("message is a required field for send_notification")

        record = {"channel": channel, "message": message, "status": "sent"}
        self.sent.append(record)
        return record

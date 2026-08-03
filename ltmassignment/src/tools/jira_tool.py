from __future__ import annotations

from typing import Any

from src.exceptions import ToolExecutionError, UnsupportedToolActionError
from src.tools.base import BaseTool


class JiraTool(BaseTool):
    """Mock Jira-like adapter: create_or_update_ticket, close_or_delete_ticket."""

    name = "jira"

    def __init__(self) -> None:
        self._tickets: dict[str, dict[str, Any]] = {}
        self._counter = 0

    def supported_actions(self) -> set[str]:
        return {"create_or_update_ticket", "close_or_delete_ticket"}

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        if action == "create_or_update_ticket":
            return self.create_or_update_ticket(**params)
        if action == "close_or_delete_ticket":
            return self.close_or_delete_ticket(**params)
        raise UnsupportedToolActionError(f"JiraTool does not support action '{action}'")

    def create_or_update_ticket(
        self,
        subject: str,
        description: str,
        reporter: str,
        ticket_id: str | None = None,
        priority: str = "medium",
    ) -> dict[str, Any]:
        if not subject or not str(subject).strip():
            raise ToolExecutionError("subject is required to create a ticket")
        if not description or not str(description).strip():
            raise ToolExecutionError("description is required to create a ticket")

        if ticket_id and ticket_id in self._tickets:
            ticket = self._tickets[ticket_id]
            ticket.update(subject=subject, description=description, priority=priority)
            ticket["status"] = "updated"
            return ticket

        self._counter += 1
        new_id = ticket_id or f"TCKT-{self._counter}"
        ticket = {
            "ticket_id": new_id,
            "subject": subject,
            "description": description,
            "reporter": reporter,
            "priority": priority,
            "status": "open",
        }
        self._tickets[new_id] = ticket
        return ticket

    def close_or_delete_ticket(self, subject: str, reporter: str, ticket_id: str | None = None) -> dict[str, Any]:
        """Destructive action: closes a ticket. Always routed through human approval.

        Closed tickets are marked, not erased, so ticket history stays queryable
        (e.g. open-vs-closed reporting).
        """
        if ticket_id and ticket_id in self._tickets:
            self._tickets[ticket_id]["status"] = "closed"
            return {"ticket_id": ticket_id, "status": "closed"}

        matches = [tid for tid, t in self._tickets.items() if t["subject"] == subject]
        for tid in matches:
            self._tickets[tid]["status"] = "closed"

        return {
            "ticket_id": ticket_id or (matches[0] if matches else None),
            "subject": subject,
            "reporter": reporter,
            "status": "closed",
            "matched_existing": bool(matches),
        }

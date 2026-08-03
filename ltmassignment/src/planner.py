from __future__ import annotations

import re
from typing import Any, Optional

from src.models import PlanStep
from src.policies import PolicyGuardrails


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return slug or "untitled-article"


def _extract_tags(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z]{4,}", text or "")
    seen: list[str] = []
    for word in words:
        lowered = word.lower()
        if lowered not in seen:
            seen.append(lowered)
    return seen[:5]


def _extract_recipient(body: str, fallback: str) -> str:
    match = re.search(r"[\w.+-]+@[\w.-]+\.\w+", body or "")
    return match.group(0) if match else fallback


def _derive_subject(body: str, limit: int = 60) -> str:
    """Synthesizes a ticket summary from the body when no subject was given.

    A ticket always needs *a* short summary line; unlike a knowledge-base
    article title (which stays a required, human-authored field), a ticket
    summary can reasonably be derived from the first line of the complaint,
    matching common intake-bot behavior.
    """
    text = " ".join((body or "").split())
    if not text:
        return "Untitled request"
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "..."


class Planner:
    """FR-03: builds an explicit, inspectable plan before any tool executes."""

    def __init__(self, policy: Optional[PolicyGuardrails] = None) -> None:
        self._policy = policy or PolicyGuardrails()

    def build_plan(self, intent: str, message: dict[str, Any]) -> list[PlanStep]:
        subject = message.get("subject", "")
        body = message.get("body", "")
        sender = message.get("sender", "")
        steps: list[PlanStep] = []
        counter = 0

        def next_id() -> str:
            nonlocal counter
            counter += 1
            return f"step-{counter}"

        if intent == "ticket_creation":
            ticket_subject = subject or _derive_subject(body)
            steps.append(
                PlanStep(
                    step_id=next_id(),
                    tool_name="sharepoint",
                    action="semantic_search",
                    params={"query": f"{subject} {body}".strip()},
                )
            )
            if self._policy.is_destructive_request(f"{subject} {body}"):
                steps.append(
                    PlanStep(
                        step_id=next_id(),
                        tool_name="jira",
                        action="close_or_delete_ticket",
                        params={"subject": ticket_subject, "reporter": sender},
                    )
                )
            else:
                steps.append(
                    PlanStep(
                        step_id=next_id(),
                        tool_name="jira",
                        action="create_or_update_ticket",
                        params={"subject": ticket_subject, "description": body, "reporter": sender},
                    )
                )
        elif intent == "knowledge_update":
            steps.append(
                PlanStep(
                    step_id=next_id(),
                    tool_name="sharepoint",
                    action="upsert_article",
                    params={
                        "article_id": _slugify(subject),
                        "title": subject,
                        "body": body,
                        "tags": _extract_tags(f"{subject} {body}"),
                    },
                )
            )
        elif intent == "notification":
            recipient = _extract_recipient(body, sender)
            steps.append(
                PlanStep(
                    step_id=next_id(),
                    tool_name="teams",
                    action="send_notification",
                    params={"channel": recipient, "message": body},
                )
            )
        # clarification / no_action intents produce no tool steps.

        return steps

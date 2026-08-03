from __future__ import annotations

TICKET_KEYWORDS = ("ticket", "jira", "bug", "outage", "broken")
KB_KEYWORDS = ("publish", "knowledge base", "kb article", "runbook", "documentation", "wiki article")
NOTIFY_KEYWORDS = ("notify", "notification", "send a message", "alert the", "inform the", "let the team know")
CLARIFICATION_MARKERS = ("not sure", "unclear", "what should", "could you clarify", "?")


class IntentClassifier:
    """FR-02: deterministic rule-based intent classification.

    Knowledge-base publishing language is checked before ticket keywords so that
    incident-related runbook/KB updates aren't misclassified as ticket creation.
    """

    def classify(self, subject: str, body: str) -> str:
        text = f"{subject or ''} {body or ''}".strip().lower()

        if not text:
            return "clarification"

        if any(keyword in text for keyword in KB_KEYWORDS):
            return "knowledge_update"

        if any(keyword in text for keyword in TICKET_KEYWORDS):
            return "ticket_creation"

        if any(keyword in text for keyword in NOTIFY_KEYWORDS):
            return "notification"

        if any(marker in text for marker in CLARIFICATION_MARKERS):
            return "clarification"

        return "no_action"

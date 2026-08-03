from __future__ import annotations

import re

INTERNAL_DOMAIN = "ltm.com"

SENSITIVE_MARKERS = ("password", "ssn", "social security", "credential", "secret key")

DESTRUCTIVE_MARKERS = ("delete", "remove", "close the ticket", "close ticket", "purge", "archive and remove")

# Least-privilege map: which roles may execute which intents without approval.
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "ticket_creation": {"employee", "ops_manager", "knowledge_manager"},
    "notification": {"employee", "ops_manager", "knowledge_manager"},
    "knowledge_update": {"knowledge_manager", "ops_manager"},
}

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
_LONG_NUMBER_RE = re.compile(r"\d{6,}")


class PolicyGuardrails:
    """FR-10 responsible-AI controls: authorization, privacy, sensitive-content checks."""

    def is_authorized(self, role: str, intent: str) -> bool:
        allowed_roles = ROLE_PERMISSIONS.get(intent)
        if allowed_roles is None:
            return True
        return role in allowed_roles

    def contains_sensitive_content(self, text: str) -> bool:
        lowered = (text or "").lower()
        return any(marker in lowered for marker in SENSITIVE_MARKERS)

    def is_destructive_request(self, text: str) -> bool:
        lowered = (text or "").lower()
        return any(marker in lowered for marker in DESTRUCTIVE_MARKERS)

    def is_external_recipient(self, address: str) -> bool:
        address = (address or "").strip().lower()
        if "@" not in address:
            return False
        return not address.endswith(f"@{INTERNAL_DOMAIN}")

    def redact(self, text: str) -> str:
        text = _EMAIL_RE.sub("[REDACTED_EMAIL]", text or "")
        text = _LONG_NUMBER_RE.sub("[REDACTED_NUMBER]", text)
        return text

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from typing import Any

from src.models import AuditEvent


class AuditLogger:
    """Structured, in-memory event trace for FR-07 observability."""

    def __init__(self, history_limit: int = 2000) -> None:
        self.events: deque[AuditEvent] = deque(maxlen=history_limit)

    def log(self, request_id: str, event: str, **data: Any) -> AuditEvent:
        entry = AuditEvent(
            request_id=request_id,
            event=event,
            timestamp=datetime.now(timezone.utc).isoformat(),
            data=data,
        )
        self.events.append(entry)
        return entry

    def for_request(self, request_id: str) -> list[AuditEvent]:
        return [e for e in self.events if e.request_id == request_id]

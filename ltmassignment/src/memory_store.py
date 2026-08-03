from __future__ import annotations

import hashlib
from collections import deque
from typing import Any, Optional

from src.models import ProcessResult


class MemoryStore:
    """Short-term workflow memory for FR-06: fingerprints, bounded history, reusable context."""

    def __init__(self, history_limit: int = 50) -> None:
        self.request_history: deque[dict[str, Any]] = deque(maxlen=history_limit)
        self._results_by_fingerprint: dict[str, ProcessResult] = {}
        self.reusable_context: dict[str, Any] = {}

    @staticmethod
    def fingerprint(message: dict[str, Any]) -> str:
        raw = "|".join(
            str(message.get(field, "")).strip().lower()
            for field in ("sender", "subject", "body")
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def find_duplicate(self, fingerprint: str) -> Optional[ProcessResult]:
        return self._results_by_fingerprint.get(fingerprint)

    def remember(self, fingerprint: str, result: ProcessResult) -> None:
        self._results_by_fingerprint[fingerprint] = result
        self.request_history.append(
            {
                "request_id": result.request_id,
                "status": result.status,
                "intent": result.intent,
            }
        )

    def set_context(self, key: str, value: Any) -> None:
        self.reusable_context[key] = value

    def get_context(self, key: str) -> Any:
        return self.reusable_context.get(key)

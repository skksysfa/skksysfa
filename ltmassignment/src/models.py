from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class IncomingMessage(BaseModel):
    """FR-01 message ingestion contract.

    Required: sender, body (a message with no content or no sender isn't a
    real business request). Everything else has a sensible default so the
    two required fields stay minimal, matching what an email/simulated/Teams
    channel adapter can always supply.
    """

    sender: str
    body: str
    subject: str = ""
    role: str = "employee"
    channel: Literal["email", "simulated", "teams"] = "simulated"
    message_id: str = Field(default_factory=lambda: f"msg-{uuid.uuid4().hex[:10]}")
    received_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @field_validator("sender", "body")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("must not be blank")
        return value


class PlanStep(BaseModel):
    step_id: str
    tool_name: str
    action: str
    params: dict[str, Any] = Field(default_factory=dict)
    requires_approval: bool = False
    reason: Optional[str] = None


class ToolExecutionResult(BaseModel):
    step_id: str
    tool_name: str
    action: str
    status: str  # "success" | "failed"
    output: Optional[dict[str, Any]] = None
    error: Optional[str] = None


class AuditEvent(BaseModel):
    request_id: str
    event: str
    timestamp: str
    data: dict[str, Any] = Field(default_factory=dict)


class ProcessResult(BaseModel):
    request_id: str
    status: str  # "completed" | "partial_failure" | "failed" | "waiting_approval"
    channel: Optional[str] = None
    message_id: Optional[str] = None
    received_at: Optional[str] = None
    intent: Optional[str] = None
    plan: list[PlanStep] = Field(default_factory=list)
    results: list[ToolExecutionResult] = Field(default_factory=list)
    waiting_approval: list[PlanStep] = Field(default_factory=list)
    summary: str
    errors: list[str] = Field(default_factory=list)
    acknowledgment: Optional[ToolExecutionResult] = None
    trace: list[AuditEvent] = Field(default_factory=list)

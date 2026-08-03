from __future__ import annotations

from collections import deque
from typing import Any, Optional

from pydantic import ValidationError as PydanticValidationError

from src.approval import ApprovalManager
from src.exceptions import TriageError, ValidationError
from src.intent_classifier import IntentClassifier
from src.memory_store import MemoryStore
from src.models import IncomingMessage, ProcessResult, ToolExecutionResult
from src.observability import AuditLogger
from src.planner import Planner
from src.policies import PolicyGuardrails
from src.tool_registry import ToolRegistry
from src.tools.jira_tool import JiraTool
from src.tools.sharepoint_tool import SharePointTool
from src.tools.teams_tool import TeamsTool


class BusinessMessageAssistant:
    """Orchestrates ingestion -> classification -> planning -> governance -> execution."""

    def __init__(self) -> None:
        self.classifier = IntentClassifier()
        self.policy = PolicyGuardrails()
        self.planner = Planner(self.policy)
        self.approval = ApprovalManager()
        self.registry = ToolRegistry()
        self.registry.register(JiraTool())
        self.registry.register(SharePointTool())
        self.registry.register(TeamsTool())
        self.memory = MemoryStore()
        self.audit = AuditLogger()
        self._request_counter = 0
        self.total_processed = 0
        self.total_pending = 0
        self.all_results: deque[ProcessResult] = deque(maxlen=200)

    @property
    def total_received(self) -> int:
        return self._request_counter

    def _next_request_id(self) -> str:
        self._request_counter += 1
        return f"req-{self._request_counter}"

    def _validate_message(self, message: Any) -> IncomingMessage:
        if not isinstance(message, dict):
            raise ValidationError("message must be a structured object")
        try:
            return IncomingMessage(**message)
        except PydanticValidationError as exc:
            fields = sorted({str(err["loc"][0]) for err in exc.errors() if err["loc"]})
            raise ValidationError(f"invalid or missing field(s): {', '.join(fields)}") from exc

    def process_message(
        self, message: dict[str, Any], approved_step_ids: Optional[list[str]] = None
    ) -> ProcessResult:
        """Records every processed result (any client, any status) for full-history observability."""
        result = self._process_message(message, approved_step_ids)
        self.all_results.append(result)
        return result

    def _process_message(
        self, message: dict[str, Any], approved_step_ids: Optional[list[str]] = None
    ) -> ProcessResult:
        approved_ids = set(approved_step_ids or [])
        request_id = self._next_request_id()
        if isinstance(message, dict):
            logged_message = {
                **message,
                "subject": self.policy.redact(str(message.get("subject") or "")),
                "body": self.policy.redact(str(message.get("body") or "")),
            }
        else:
            logged_message = message
        self.audit.log(request_id, "request_received", message=logged_message)

        try:
            incoming = self._validate_message(message)
        except ValidationError as exc:
            self.audit.log(request_id, "validation_failed", error=str(exc))
            self.total_processed += 1
            return ProcessResult(
                request_id=request_id,
                status="failed",
                summary=f"Message rejected: {exc}",
                errors=[str(exc)],
                trace=self.audit.for_request(request_id),
            )

        message = incoming.model_dump()
        self.audit.log(
            request_id,
            "message_ingested",
            channel=incoming.channel,
            message_id=incoming.message_id,
        )

        fingerprint = self.memory.fingerprint(message)
        cached = self.memory.find_duplicate(fingerprint)
        if cached is not None and not approved_ids:
            self.audit.log(
                request_id, "duplicate_detected", original_request_id=cached.request_id
            )
            self.total_processed += 1
            duplicate_summary = f"Duplicate of {cached.request_id}: {cached.summary}"
            acknowledgment = self._send_acknowledgment(request_id, incoming.sender, duplicate_summary)
            return cached.model_copy(
                update={
                    "request_id": request_id,
                    "channel": incoming.channel,
                    "message_id": incoming.message_id,
                    "received_at": incoming.received_at,
                    "status": "duplicate_suppressed",
                    "summary": duplicate_summary,
                    "acknowledgment": acknowledgment,
                    "trace": self.audit.for_request(request_id),
                }
            )

        intent = self.classifier.classify(message.get("subject", ""), message.get("body", ""))
        self.audit.log(request_id, "intent_classified", intent=intent)

        plan = self.planner.build_plan(intent, message)
        self.audit.log(
            request_id, "plan_generated", plan=[step.model_dump() for step in plan]
        )

        for step in plan:
            self.approval.evaluate(step, intent, message, self.policy)

        results: list[ToolExecutionResult] = []
        waiting = []
        errors: list[str] = []

        for step in plan:
            if step.requires_approval and step.step_id not in approved_ids:
                waiting.append(step)
                self.audit.log(
                    request_id,
                    "step_waiting_approval",
                    step_id=step.step_id,
                    reason=step.reason,
                )
                continue
            try:
                output = self.registry.execute(step.tool_name, step.action, step.params)
                results.append(
                    ToolExecutionResult(
                        step_id=step.step_id,
                        tool_name=step.tool_name,
                        action=step.action,
                        status="success",
                        output=output,
                    )
                )
                self.audit.log(
                    request_id,
                    "tool_executed",
                    step_id=step.step_id,
                    tool_name=step.tool_name,
                    action=step.action,
                )
            except TriageError as exc:
                errors.append(str(exc))
                results.append(
                    ToolExecutionResult(
                        step_id=step.step_id,
                        tool_name=step.tool_name,
                        action=step.action,
                        status="failed",
                        error=str(exc),
                    )
                )
                self.audit.log(
                    request_id, "tool_failed", step_id=step.step_id, error=str(exc)
                )

        completed_count = sum(1 for r in results if r.status == "success")
        failed_count = sum(1 for r in results if r.status == "failed")

        if waiting:
            status = "waiting_approval"
        elif failed_count and completed_count:
            status = "partial_failure"
        elif failed_count:
            status = "failed"
        elif intent == "clarification":
            status = "needs_clarification"
        else:
            status = "completed"

        summary = self._build_summary(intent, status, results, waiting, errors, message)
        acknowledgment = self._send_acknowledgment(request_id, incoming.sender, summary)

        result = ProcessResult(
            request_id=request_id,
            status=status,
            channel=incoming.channel,
            message_id=incoming.message_id,
            received_at=incoming.received_at,
            intent=intent,
            plan=plan,
            results=results,
            waiting_approval=waiting,
            summary=summary,
            errors=errors,
            acknowledgment=acknowledgment,
            trace=self.audit.for_request(request_id),
        )

        if status in ("waiting_approval", "needs_clarification"):
            self.total_pending += 1
        else:
            self.total_processed += 1
            self.memory.remember(fingerprint, result)
            if intent == "knowledge_update" and status == "completed":
                self.memory.set_context("last_kb_update_subject", message.get("subject"))

        return result

    def _send_acknowledgment(self, request_id: str, sender: str, summary: str) -> ToolExecutionResult:
        """FR-09 response generation, realized as an actual reply to the requester.

        This always replies to the original sender, never a third party, so it
        is intentionally not run through ApprovalManager/PolicyGuardrails: those
        gates exist to control *new* outbound actions to other people, not a
        courtesy acknowledgment back to whoever asked the question.
        """
        reply_text = f"Hi {sender}, thanks for your message (ref: {request_id}). {summary}"
        try:
            output = self.registry.execute(
                "teams", "send_notification", {"channel": sender, "message": reply_text}
            )
            self.audit.log(request_id, "acknowledgment_sent", recipient=sender)
            return ToolExecutionResult(
                step_id="ack", tool_name="teams", action="send_notification", status="success", output=output
            )
        except TriageError as exc:
            self.audit.log(request_id, "acknowledgment_failed", error=str(exc))
            return ToolExecutionResult(
                step_id="ack", tool_name="teams", action="send_notification", status="failed", error=str(exc)
            )

    def _build_summary(
        self,
        intent: str,
        status: str,
        results: list[ToolExecutionResult],
        waiting: list,
        errors: list[str],
        message: dict[str, Any],
    ) -> str:
        if status == "needs_clarification":
            return (
                "Intent is ambiguous from the message provided. Please clarify whether this "
                "request needs a ticket, a knowledge-base update, or a team notification, and "
                f"resubmit (original subject: '{message.get('subject', '')}')."
            )

        parts = [f"Intent: {intent}.", f"Status: {status}."]
        completed = [r for r in results if r.status == "success"]
        if completed:
            parts.append(f"{len(completed)} action(s) completed.")
        if waiting:
            parts.append(f"{len(waiting)} step(s) awaiting human approval.")
        if errors:
            parts.append(f"{len(errors)} error(s) occurred.")
        if not completed and not waiting and not errors:
            parts.append("No action was required.")
        return " ".join(parts)

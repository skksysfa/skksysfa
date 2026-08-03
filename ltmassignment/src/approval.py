from __future__ import annotations

from typing import Any

from src.models import PlanStep
from src.policies import INTERNAL_DOMAIN, PolicyGuardrails


class ApprovalManager:
    """FR-05 human approval gate: marks risky/unauthorized/ambiguous steps for approval."""

    def evaluate(
        self,
        step: PlanStep,
        intent: str,
        message: dict[str, Any],
        policy: PolicyGuardrails,
    ) -> PlanStep:
        role = message.get("role", "employee")
        reasons: list[str] = []

        if not policy.is_authorized(role, intent):
            reasons.append(f"role '{role}' is not authorized to perform '{intent}' unattended")

        if step.tool_name == "teams" and step.action == "send_notification":
            recipient = str(step.params.get("channel", ""))
            if policy.is_external_recipient(recipient):
                reasons.append(f"recipient '{recipient}' is external to the trusted @{INTERNAL_DOMAIN} domain")

        if step.action == "close_or_delete_ticket":
            reasons.append("destructive action requires human approval")

        step_text = " ".join(str(v) for v in step.params.values())
        if policy.contains_sensitive_content(step_text) or policy.contains_sensitive_content(
            f"{message.get('subject', '')} {message.get('body', '')}"
        ):
            reasons.append("sensitive content detected in request")

        if reasons:
            step.requires_approval = True
            step.reason = "; ".join(reasons)

        return step

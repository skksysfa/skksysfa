import pytest

from src.agents import BusinessMessageAssistant
from src.main import SAMPLE_MESSAGES


@pytest.fixture
def assistant():
    return BusinessMessageAssistant()


# FR-01: message ingestion (at least three messages)
def test_ingests_three_business_messages(assistant):
    assert len(SAMPLE_MESSAGES) >= 3
    results = [assistant.process_message(msg) for msg in SAMPLE_MESSAGES]
    message_ids = set()
    for result in results:
        assert result.request_id
        assert result.channel in ("email", "simulated", "teams")
        assert result.message_id
        message_ids.add(result.message_id)
        assert result.status in {
            "completed",
            "partial_failure",
            "failed",
            "waiting_approval",
            "duplicate_suppressed",
        }
    assert len(message_ids) == 3  # each ingested message gets its own identity


# FR-01: ingestion defaults channel/message_id/role when the caller omits them
def test_message_ingestion_defaults_optional_fields(assistant):
    result = assistant.process_message(
        {"sender": "ops@contoso.com", "body": "Please create a ticket for X outage."}
    )
    assert result.channel == "simulated"
    assert result.message_id.startswith("msg-")
    assert result.status == "completed"


# FR-01/FR-08: ingestion rejects a channel outside the supported set
def test_invalid_channel_is_rejected(assistant):
    result = assistant.process_message(
        {"sender": "ops@contoso.com", "channel": "slack", "body": "test"}
    )
    assert result.status == "failed"
    assert "channel" in result.errors[0]


# FR-01: ingestion accepts the Teams channel alongside email and simulated
def test_teams_channel_is_accepted(assistant):
    result = assistant.process_message(
        {
            "sender": "it.support@ltm.com",
            "channel": "teams",
            "subject": "VPN access request",
            "body": "Please create a ticket to restore VPN access for a new remote employee.",
        }
    )
    assert result.channel == "teams"
    assert result.status == "completed"


# FR-03 planner: a ticket summary is derived from the body when no subject is given
def test_ticket_subject_is_derived_when_missing(assistant):
    assistant.process_message(
        {"sender": "ops@contoso.com", "body": "Please create a ticket for X outage."}
    )
    jira_tool = assistant.registry.get_tool("jira")
    ticket = next(iter(jira_tool._tickets.values()))
    assert ticket["subject"] == "Please create a ticket for X outage."


# FR-02 intent classification, FR-03 planner, FR-04 tool execution
def test_ticket_intent_executes_search_and_jira(assistant):
    message = {
        "sender": "ops@contoso.com",
        "role": "employee",
        "subject": "Checkout outage",
        "body": "Please create a ticket for checkout API outage affecting all customers.",
    }
    result = assistant.process_message(message)

    assert result.intent == "ticket_creation"
    assert [step.tool_name for step in result.plan] == ["sharepoint", "jira"]
    assert result.status == "completed"
    assert len(result.results) == 2
    assert all(r.status == "success" for r in result.results)

    jira_result = next(r for r in result.results if r.tool_name == "jira")
    assert jira_result.output["ticket_id"].startswith("TCKT-")


# FR-06 memory: duplicate suppression / idempotency
def test_duplicate_request_is_idempotent(assistant):
    message = {
        "sender": "ops@contoso.com",
        "role": "employee",
        "subject": "Checkout outage",
        "body": "Please create a ticket for checkout API outage affecting all customers.",
    }

    first = assistant.process_message(message)
    second = assistant.process_message(message)

    assert first.status == "completed"
    assert second.status == "duplicate_suppressed"
    assert first.request_id != second.request_id

    jira_tool = assistant.registry.get_tool("jira")
    assert len(jira_tool._tickets) == 1  # no duplicate ticket created


# FR-08 error handling: malformed input
def test_malformed_input_returns_failed_result(assistant):
    result = assistant.process_message({"sender": "ops@contoso.com", "subject": "no body"})
    assert result.status == "failed"
    assert result.errors
    assert "body" in result.errors[0]


# FR-05 human approval + FR-10 responsible AI: external notification
def test_external_notification_requires_human_approval(assistant):
    message = {
        "sender": "ops@contoso.com",
        "role": "employee",
        "subject": "Notify support team",
        "body": "Please notify partner.contact@gmail.com that the payment service is back online.",
    }
    result = assistant.process_message(message)

    assert result.intent == "notification"
    assert result.status == "waiting_approval"
    assert len(result.waiting_approval) == 1
    assert "external" in result.waiting_approval[0].reason


# FR-05 human approval + FR-10 responsible AI: unauthorized role
def test_unauthorized_kb_update_needs_approval(assistant):
    message = {
        "sender": "employee@contoso.com",
        "role": "employee",
        "subject": "Publish incident response runbook",
        "body": "Please publish the incident response runbook to the knowledge base.",
    }
    result = assistant.process_message(message)

    assert result.intent == "knowledge_update"
    assert result.status == "waiting_approval"
    assert len(result.waiting_approval) == 1
    assert "not authorized" in result.waiting_approval[0].reason


# FR-05 human approval: destructive actions must always be gated
def test_destructive_ticket_action_requires_approval(assistant):
    message = {
        "sender": "ops@contoso.com",
        "role": "ops_manager",
        "subject": "Old onboarding ticket",
        "body": "Please delete the old onboarding ticket, it is a duplicate and no longer needed.",
    }
    result = assistant.process_message(message)

    assert result.intent == "ticket_creation"
    jira_step = next(s for s in result.plan if s.tool_name == "jira")
    assert jira_step.action == "close_or_delete_ticket"
    assert result.status == "waiting_approval"
    assert any("destructive" in step.reason for step in result.waiting_approval)


# FR-02 intent classification: ambiguous messages request clarification instead of silently doing nothing
def test_ambiguous_message_requests_clarification(assistant):
    message = {
        "sender": "employee@contoso.com",
        "role": "employee",
        "subject": "Quick question",
        "body": "Not sure who owns this, can you check?",
    }
    result = assistant.process_message(message)

    assert result.intent == "clarification"
    assert result.status == "needs_clarification"
    assert not result.plan
    assert "clarify" in result.summary.lower()


# FR-02 intent classification: informational messages with no actionable request take no action
def test_informational_message_takes_no_action(assistant):
    message = {
        "sender": "employee@contoso.com",
        "role": "employee",
        "subject": "FYI",
        "body": "Sharing the meeting notes from yesterday for your records.",
    }
    result = assistant.process_message(message)

    assert result.intent == "no_action"
    assert result.status == "completed"
    assert not result.plan


# FR-05 human approval: approved_step_ids unblocks and executes the held step
def test_approved_step_executes_after_resubmission(assistant):
    message = {
        "sender": "ops@contoso.com",
        "role": "ops_manager",
        "subject": "Old onboarding ticket",
        "body": "Please delete the old onboarding ticket, it is a duplicate and no longer needed.",
    }
    first = assistant.process_message(message)
    assert first.status == "waiting_approval"
    held_step_id = first.waiting_approval[0].step_id

    second = assistant.process_message(message, approved_step_ids=[held_step_id])
    assert second.status == "completed"
    executed_ids = {r.step_id for r in second.results}
    assert held_step_id in executed_ids


# FR-06 memory: successful knowledge_update persists reusable context for subsequent requests
def test_reusable_context_stored_after_kb_update(assistant):
    message = {
        "sender": "kb.manager@ltm.com",
        "role": "knowledge_manager",
        "subject": "Publish incident response runbook",
        "body": "Please publish the incident response runbook to the knowledge base.",
    }
    result = assistant.process_message(message)
    assert result.status == "completed"
    assert assistant.memory.get_context("last_kb_update_subject") == "Publish incident response runbook"


# FR-07 observability: trace captures required events with timestamps tied to the request_id
def test_trace_contains_required_observability_events(assistant):
    message = {
        "sender": "ops@contoso.com",
        "role": "employee",
        "subject": "Checkout outage",
        "body": "Please create a ticket for checkout API outage affecting all customers.",
    }
    result = assistant.process_message(message)

    assert result.trace, "trace must not be empty"
    event_names = {e.event for e in result.trace}
    assert {"request_received", "intent_classified", "plan_generated", "tool_executed"}.issubset(event_names)
    for event in result.trace:
        assert event.request_id == result.request_id
        assert event.timestamp


# FR-09 response generation: acknowledgment is sent back to the original sender with the summary
def test_acknowledgment_returned_to_sender(assistant):
    message = {
        "sender": "ops@contoso.com",
        "role": "employee",
        "subject": "Checkout outage",
        "body": "Please create a ticket for checkout API outage affecting all customers.",
    }
    result = assistant.process_message(message)

    assert result.acknowledgment is not None
    assert result.acknowledgment.status == "success"
    assert "ops@contoso.com" in result.acknowledgment.output["channel"]
    assert result.summary in result.acknowledgment.output["message"]


# FR-10 responsible AI: sensitive content in the request body triggers the approval gate
def test_sensitive_content_triggers_approval_gate(assistant):
    message = {
        "sender": "ops@contoso.com",
        "role": "employee",
        "subject": "Checkout outage",
        "body": "Please create a ticket. The system password is 12345.",
    }
    result = assistant.process_message(message)

    assert result.status == "waiting_approval"
    assert any("sensitive" in step.reason for step in result.waiting_approval)


# FR-10 responsible AI: PII (email addresses) in the message body is redacted in the audit trace
def test_pii_redacted_in_audit_trace(assistant):
    message = {
        "sender": "ops@contoso.com",
        "role": "employee",
        "subject": "Notify support team",
        "body": "Please notify support.team@ltm.com that the payment service is back online.",
    }
    result = assistant.process_message(message)

    received_event = next(e for e in result.trace if e.event == "request_received")
    logged_body = received_event.data["message"]["body"]
    assert "support.team@ltm.com" not in logged_body
    assert "[REDACTED_EMAIL]" in logged_body


# FR-08 error handling: tool execution failure surfaced gracefully
def test_tool_failure_is_reported_gracefully(assistant):
    message = {
        "sender": "kb.manager@contoso.com",
        "role": "knowledge_manager",
        "subject": "",
        "body": "Please publish this update to the knowledge base article.",
    }
    result = assistant.process_message(message)

    assert result.intent == "knowledge_update"
    assert result.status == "failed"
    assert len(result.errors) == 1
    assert "title" in result.errors[0]
    assert result.results[0].status == "failed"

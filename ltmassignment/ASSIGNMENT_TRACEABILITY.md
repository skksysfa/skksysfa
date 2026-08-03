# Assignment Traceability Matrix

## Functional Requirements

| ID | Requirement | Implementation Evidence | Validation Evidence |
|---|---|---|---|
| FR-01 | Message ingestion (at least three messages) | [src/main.py](src/main.py) defines and processes three sample messages; API accepts structured message payloads via [src/api.py](src/api.py). | [tests/test_agents.py](tests/test_agents.py) test_ingests_three_business_messages |
| FR-02 | Intent classification | [src/intent_classifier.py](src/intent_classifier.py) classifies into ticket_creation, knowledge_update, notification, clarification, no_action. | [tests/test_agents.py](tests/test_agents.py) test_ticket_intent_executes_search_and_jira, test_unauthorized_kb_update_needs_approval, test_external_notification_requires_human_approval, test_ambiguous_message_requests_clarification, test_informational_message_takes_no_action |
| FR-03 | Planner | [src/planner.py](src/planner.py) builds explicit pre-execution plan steps, including routing destructive ticket language to a distinct approval-gated action. | [src/agents.py](src/agents.py) logs plan_generated and executes from plan |
| FR-04 | Tool execution | Mock adapters in [src/tools/jira_tool.py](src/tools/jira_tool.py), [src/tools/sharepoint_tool.py](src/tools/sharepoint_tool.py), [src/tools/teams_tool.py](src/tools/teams_tool.py). | [tests/test_tools.py](tests/test_tools.py) adapter and registry tests |
| FR-05 | Human approval | [src/approval.py](src/approval.py) + [src/policies.py](src/policies.py) gate sensitive/external/unauthorized/destructive actions. Ambiguous messages are handled separately (see FR-02): with no concrete plan to approve, the agent asks the sender to clarify rather than routing an empty plan into the approval queue. | [tests/test_agents.py](tests/test_agents.py) test_external_notification_requires_human_approval, test_unauthorized_kb_update_needs_approval, test_destructive_ticket_action_requires_approval, test_approved_step_executes_after_resubmission |
| FR-06 | Memory | [src/memory_store.py](src/memory_store.py) stores fingerprints/history/context. | [tests/test_agents.py](tests/test_agents.py) test_duplicate_request_is_idempotent, test_reusable_context_stored_after_kb_update |
| FR-07 | Observability | [src/observability.py](src/observability.py) structured event logging; trace returned in [src/models.py](src/models.py) ProcessResult. | [tests/test_agents.py](tests/test_agents.py) test_trace_contains_required_observability_events |
| FR-08 | Error handling | [src/exceptions.py](src/exceptions.py) + graceful handling in [src/agents.py](src/agents.py); tool validation failures in [src/tool_registry.py](src/tool_registry.py). | [tests/test_agents.py](tests/test_agents.py) malformed and tool-failure tests; [tests/test_tools.py](tests/test_tools.py) invalid action test |
| FR-09 | Response generation | Concise outcome summary built in [src/agents.py](src/agents.py). | [tests/test_agents.py](tests/test_agents.py) test_acknowledgment_returned_to_sender |
| FR-10 | Responsible AI controls | Role authorization, sensitive-content detection, traceability in [src/policies.py](src/policies.py), [src/approval.py](src/approval.py), [src/observability.py](src/observability.py). | [tests/test_agents.py](tests/test_agents.py) test_sensitive_content_triggers_approval_gate, test_pii_redacted_in_audit_trace, test_external_notification_requires_human_approval, test_unauthorized_kb_update_needs_approval |

## Required Design Document Coverage

The assignment's own "Required Design Document Structure" table numbers its five required
sections 1-4 and 6 (it does not define a "5"). Reviewer focus for every required row is the
same: *clarity, completeness, feasibility and enterprise-readiness*.

| Required Section | What to Include (per assignment) | Evidence | Diagram |
|---|---|---|---|
| 1. Architecture Overview | Logical components: Orchestrator, Planner, Intent Classifier, Tool Registry, Memory, Approval Manager, Observability, Policy Guardrails | [DESIGN.md](DESIGN.md) Section 1 | Figure 1 — Component Diagram |
| 2. Data Flow and Control Flow | Step-by-step flow from message ingestion through final response | [DESIGN.md](DESIGN.md) Section 2 | Figure 2 — Sequence Diagram |
| 3. Memory Strategy | Short-term state, persistent context, retention assumptions and privacy controls | [DESIGN.md](DESIGN.md) Section 3 | Figure 3 — Memory Flow Diagram |
| 4. Security and Governance | Authentication assumptions, authorization model, data minimization, PII handling, auditability and model/tool access controls | [DESIGN.md](DESIGN.md) Section 4 | Figure 4 — Approval Decision Flow |
| 6. Operational Considerations | Logging, monitoring, failure handling, deployment assumptions, scalability and future enhancements | [DESIGN.md](DESIGN.md) Section 6 | Figure 5 — Observability and Operations Diagram |

**Bonus, not required by the assignment:** [DESIGN.md](DESIGN.md) Section 5 ("Non-Functional
Requirements and Best Practices") sits between the required Section 4 and Section 6 as an
additional deep-dive — it does not displace or renumber either required section.

## Non-Functional Readiness Notes

See [DESIGN.md](DESIGN.md) Section 5 for the full breakdown with file-level evidence. Summary:

- Code quality: separated classifier/planner/policies/registry/memory/observability modules under [src](src); full type-hint coverage on all business-logic modules; no hard-coded secrets.
- Security by design: no real credentials, mock adapters only; explicit authorization checks (`PolicyGuardrails.is_authorized`); planning/execution strictly separated (`Planner` has no side effects, only `ToolRegistry.execute` acts).
- Testability: deterministic tests in [tests](tests); rule-based (non-LLM) classifier/planner guarantee reproducible output; business logic depends only on the `ToolRegistry` contract, not concrete tool implementations.
- Observability: structured per-request event trace with a stable `request_id`; typed exception hierarchy (`ValidationError`/`ToolExecutionError`/`UnsupportedToolActionError`) for error categorization; queryable via `/logs` and `/results` and rendered in the dashboard's Decision trail.
- Reliability: duplicate suppression (idempotency), partial-failure status, explicit error reporting; retries intentionally omitted for deterministic mock tools (documented rationale in DESIGN.md).
- Responsible AI: human approval gate before destructive/external/unauthorized/sensitive actions; rule-based generation prevents fabricated claims; `PolicyGuardrails.redact()` scrubs email/number patterns from the audit-logged message copy while preserving the original for legitimate tool use.
- Maintainability: tool registry and clear extension points; [README.md](README.md) written for a new reviewer to run the project in minutes.
- Operational readiness: deployment assumptions, monitoring metrics, access model, and failure modes documented in DESIGN.md Section 6.

## Run Commands

```powershell
Set-Location C:/Users/Dell/skksysfa/ltmassignment
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/python.exe -m uvicorn src.api:app --host 127.0.0.1 --port 8080
```

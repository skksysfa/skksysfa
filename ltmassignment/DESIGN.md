# Design Document - Business Message Triage Assistant

## 1. Architecture Overview

### Logical Components
- Orchestrator: `BusinessMessageAssistant` coordinates end-to-end request handling.
- Intent Classifier: `IntentClassifier` maps incoming text to one of five intents: ticket creation, knowledge update, notification, clarification, no action.
- Planner: `Planner` generates transparent plan steps before any execution.
- Tool Registry: `ToolRegistry` resolves tool names and validates supported actions.
- Mock Tool Adapters:
  - Jira-like: `JiraTool` with `create_or_update_ticket` and `close_or_delete_ticket` (destructive, always approval-gated)
  - SharePoint-like: `SharePointTool` with `semantic_search` and `upsert_article`
  - Teams/Email-like: `TeamsTool` with `send_notification`
- Approval Manager: `ApprovalManager` marks high-risk steps as approval-gated.
- Memory: `MemoryStore` keeps short-term workflow state and reusable context.
- Observability: `AuditLogger` captures structured events for traceability.
- Policy Guardrails: `PolicyGuardrails` applies privacy, authorization, and sensitive-content checks.

### Component Diagram

```mermaid
graph TD
    Client["Client\n(HTTP POST /triage)"] --> API["FastAPI Layer\n(src/api.py)"]
    API --> Orchestrator["Orchestrator\nBusinessMessageAssistant"]

    Orchestrator --> Classifier["Intent Classifier"]
    Orchestrator --> Planner["Planner"]
    Orchestrator --> Approval["Approval Manager"]
    Orchestrator --> Policy["Policy Guardrails"]
    Orchestrator --> Registry["Tool Registry"]
    Orchestrator --> Memory["Memory Store"]
    Orchestrator --> Audit["Audit Logger\n(Observability)"]

    Registry --> Jira["Mock Jira Tool"]
    Registry --> SharePoint["Mock SharePoint Tool"]
    Registry --> Teams["Mock Teams Tool"]

    Planner -.reads rules from.-> Policy
    Approval -.reads rules from.-> Policy

    style Orchestrator fill:#dc3535,stroke:#a82828,color:#fff
    style API fill:#336273,stroke:#1f4552,color:#fff
    style Client fill:#e9e9e9,stroke:#767676,color:#101010
```

*Figure 1: One orchestrator coordinates 9 independently testable internal services; the Tool Registry is the only path that reaches the three mock tool adapters.*

### Model and Tool Choices
- Model approach: deterministic rule-based classifier/planner for reproducibility and testability.
- Tool choice: fully mocked/in-memory adapters to satisfy local execution with no external credentials.
- Execution choice: explicit action contracts (`tool_name + action + params`) to prevent accidental implicit behavior.

### Guardrails and Failure Strategy
- Guardrails run before tool execution.
- Unsupported tool/action calls fail fast through registry validation.
- Sensitive actions are deferred to human approval. Ambiguous messages are handled
  differently: since no concrete plan exists yet for a human approver to review, the
  agent returns the request to the original sender for clarification instead of routing
  it into the approval queue.
- Partial failures are surfaced with per-tool error details and preserved trace.

## 2. Data Flow and Control Flow

1. Ingestion: API/CLI accepts incoming business message payload.
2. Validation: Message schema is validated (required body, structured fields).
3. Duplicate check: fingerprint-based idempotency avoids repeated execution.
4. Classification: intent is determined from message subject/body. If the message is
   ambiguous (intent = clarification), processing stops here — there is no action yet to
   plan or approve, so the agent returns a clarification request to the sender instead of
   continuing to steps 5-7.
5. Planning: a step-by-step plan is generated and exposed (for classified, actionable intents).
6. Governance checks:
   - Authorization by role and action.
   - Sensitive-content detection.
   - High-risk policy checks (external, destructive).
7. Approval gate:
   - Steps requiring approval transition to `waiting_approval`.
   - Non-approved risky steps are not executed.
8. Execution:
   - Registry validates tool/action.
   - Tool adapter executes deterministic mock behavior.
9. Memory update:
   - Request history and status are persisted in short-term memory.
   - Reusable context (for example latest KB update) can be stored.
10. Final response:
   - Concise summary includes completed actions, pending approvals, failures.
   - Structured trace contains decisions and tool-call records.

### Sequence Diagram

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Orchestrator
    participant M as Memory Store
    participant IC as Intent Classifier
    participant P as Planner
    participant AM as Approval Manager
    participant TR as Tool Registry
    participant AL as Audit Logger

    C->>O: POST /triage (message)
    O->>AL: log request_received (redacted copy)
    O->>O: validate schema
    O->>M: fingerprint(message)
    alt duplicate found
        M-->>O: cached result
        O-->>C: duplicate_suppressed (cached summary)
    else new request
        O->>IC: classify(subject, body)
        IC-->>O: intent
        O->>AL: log intent_classified
        alt intent == clarification
            O-->>C: needs_clarification
        else actionable intent
            O->>P: build_plan(intent, message)
            P-->>O: plan steps
            O->>AL: log plan_generated
            O->>AM: evaluate(step, policy) for each step
            AM-->>O: approval decision per step
            loop each approved step
                O->>TR: execute(tool_name, action, params)
                TR-->>O: result / error
                O->>AL: log tool_executed / tool_failed
            end
            O->>M: remember(fingerprint, result)
            O-->>C: ProcessResult (summary, plan, trace)
        end
    end
```

*Figure 2: Ambiguous messages and duplicates short-circuit early (steps 5-8 never run); every other path reaches the Tool Registry only after the Approval Manager has cleared each step.*

## 3. Memory Strategy

### Short-Term State
- Request fingerprint set for duplicate detection.
- Request history ring buffer (bounded) for recent workflows.
- Per-request status and metadata for audit and debugging.

### Reusable Context
- Key-value context store for lightweight carryover (for example last knowledge article update).

### Retention and Privacy Controls
- In-memory store with bounded history (no hardcoded secrets, no external persistence by default).
- Redaction and minimization in logs reduce accidental sensitive leakage.

### Memory Flow Diagram

```mermaid
graph TD
    Msg["Incoming message\n(sender, subject, body)"] --> FP["SHA-256 fingerprint\nhash(sender|subject|body)"]
    FP --> Lookup{"Fingerprint seen\nbefore?"}
    Lookup -- "Yes" --> Dup["Return cached ProcessResult\nstatus = duplicate_suppressed\n(no tools re-executed)"]
    Lookup -- "No" --> Process["Run full pipeline\n(classify -> plan -> approve -> execute)"]
    Process --> Store["MemoryStore.remember()\nbounded 50-entry history"]
    Process -. "if intent == knowledge_update" .-> Ctx["set_context()\nreusable key/value store\ne.g. last_kb_update_subject"]
    Ctx --> Read["Read later by any future\nrequest via get_context()"]

    style FP fill:#336273,stroke:#1f4552,color:#fff
    style Dup fill:#dc3535,stroke:#a82828,color:#fff
    style Ctx fill:#a9a467,stroke:#7b7639,color:#101010
```

*Figure 3: Two independent memory mechanisms share one store — idempotency (fingerprint -> duplicate short-circuit) and reusable context (explicit key/value carryover between otherwise-unrelated requests).*

## 4. Security and Governance

### Authentication Assumptions
- Local demo assumes trusted invocation context.
- Real deployment should integrate identity provider and API auth.

### Authorization Model
- Role-to-action policy enforces least privilege.
- Unauthorized actions become approval-required rather than silently executed.

### Data Minimization and PII Handling
- Guardrails detect sensitive markers.
- Redaction utility removes email-like and long numeric patterns from text when needed.
- No plaintext credentials are required or stored.

### Auditability and Traceability
- Every request logs:
  - request ID
  - intent
  - generated plan
  - approval decisions
  - tool execution outcomes
  - failure exceptions

### Hallucination Risk Controls
- Deterministic planning and bounded mock tools prevent fabricated external claims.
- Responses are generated from explicit state transitions and tool outputs.

### Model/Tool Access Controls
- No LLM/model API access exists in this assignment's scope — the classifier and
  planner are deterministic Python, not a hosted model, so there is no external
  model endpoint to secure.
- Tool access is contract-bound, not open invocation: `ToolRegistry.execute`
  only accepts a registered tool name paired with one of that tool's declared
  `supported_actions()`; anything else raises `UnsupportedToolActionError`
  before any code runs (`tests/test_tools.py::test_registry_rejects_invalid_tool_call`).
- Each mock tool only exposes the specific actions it declares (e.g. `JiraTool`
  exposes exactly `create_or_update_ticket` and `close_or_delete_ticket`) — there
  is no generic "run arbitrary command" surface for any tool.

### Approval Decision Flow

```mermaid
graph TD
    Step["Plan step generated by Planner"] --> Check{"PolicyGuardrails checks:\ndestructive action?\nexternal recipient?\nunauthorized role?\nsensitive content?"}
    Check -- "None triggered" --> Auto["requires_approval = False\n-> executes immediately"]
    Check -- "One or more triggered" --> Gate["requires_approval = True\nApprovalManager.evaluate()"]
    Gate --> Wait["status = waiting_approval\nstep held, NOT executed\nreason recorded + logged"]
    Wait --> Human{"Human reviews\nin dashboard"}
    Human -- "Approve" --> Resubmit["Client resubmits same message\nwith step_id in approved_step_ids"]
    Resubmit --> Exec["Tool Registry executes\nthe now-approved step"]
    Human -- "No action" --> Wait

    style Gate fill:#dc3535,stroke:#a82828,color:#fff
    style Wait fill:#ff5e4f,stroke:#a82828,color:#101010
    style Auto fill:#a9a467,stroke:#7b7639,color:#101010
    style Exec fill:#336273,stroke:#1f4552,color:#fff
```

*Figure 4: A risky step is never silently executed — it is held in `waiting_approval` until a human explicitly clears it, verified end-to-end by the dashboard's Approve button and `tests/test_agents.py`.*

## 5. Non-Functional Requirements and Best Practices

### Code Quality
- One responsibility per module: `intent_classifier.py`, `planner.py`, `policies.py`,
  `approval.py`, `memory_store.py`, `observability.py`, `tool_registry.py`,
  `tools/*.py` are each independently readable and testable.
- Full type-hint coverage across all business-logic modules (models, agents, planner,
  policies, approval, memory, observability, tool registry, tools). FastAPI route
  handlers in `api.py` omit explicit return annotations, relying on
  `response_model=` for the same guarantee — a common, accepted FastAPI pattern.
- No hard-coded secrets anywhere in the codebase; the only credential-like string is
  the `SENSITIVE_MARKERS` keyword list used to *detect* sensitive content, not an
  actual credential.

### Security by Design
- No real credentials or enterprise access anywhere — every tool adapter is an
  in-memory mock (`src/tools/*.py`).
- Explicit authorization checks (`PolicyGuardrails.is_authorized`) gate every
  intent against a least-privilege role map before execution.
- Planning and execution are strictly separated: `Planner.build_plan` produces a
  plan with zero side effects; `ToolRegistry.execute` is the only code path that
  performs an action, and only after `ApprovalManager` has cleared each step.

### Testability
- All tool adapters are deterministic in-memory mocks with no network calls.
- The classifier and planner are rule-based (no LLM), so identical input always
  produces identical output — every test in `tests/` is fully deterministic.
- Business logic (`agents.py`, `planner.py`, `policies.py`) has zero direct
  dependency on the tool implementations; it only depends on the `ToolRegistry`
  contract, so tools can be swapped or mocked further without touching orchestration.

### Observability
- Every request emits a structured, timestamped event trace
  (`request_received → message_ingested → intent_classified → plan_generated →
  tool_executed*/tool_failed* → acknowledgment_sent`), keyed by a stable `request_id`.
- Errors are categorized through a typed exception hierarchy
  (`ValidationError`, `ToolExecutionError`, `UnsupportedToolActionError`, all under
  `TriageError`), not raw/uncategorized exceptions.
- The full trace is queryable per-request (`GET /logs?request_id=...`) and in
  aggregate (`GET /logs`, `GET /results`), and is rendered in the dashboard's
  "Decision trail" panel for auditable, step-by-step review.

### Reliability
- Tool failures are caught per-step and reported as structured errors without
  aborting the rest of the plan; completed steps are preserved
  (`partial_failure` status).
- Duplicate requests are idempotent: an identical `(sender, subject, body)`
  fingerprint returns the original outcome instead of re-executing side effects
  (verified: re-submitting an identical ticket request does not create a second
  Jira ticket).
- Retries are deliberately **not** implemented for tool calls: every tool in this
  assignment is a deterministic in-memory mock with no transient/network failure
  mode, so a retry would just reproduce the same deterministic failure. The
  extension point exists (`ToolRegistry.execute`) for a production deployment to
  add retry/backoff around real network-backed adapters.
- Safe fallback responses: malformed input, unsupported tool/action calls, and
  tool exceptions all return a well-formed `ProcessResult` with a clear status
  and error message — the API never returns an unhandled 500 for a
  business-logic failure.

### Responsible AI
- Human approval is required before any destructive, external-recipient,
  unauthorized-role, or sensitive-content action executes (`FR-05`, verified via
  `tests/test_agents.py`).
- No unsupported claims: the system is rule-based, not generative — every piece
  of output text is either a fixed template or directly derived from the
  incoming message and tool outputs, so it cannot fabricate facts.
- Source context is preserved end-to-end: tool outputs (Jira ticket IDs,
  SharePoint article matches) and the original message are retained in the
  result and trace, so every decision is traceable back to its source input.
- Sensitive data exposure is minimized: `PolicyGuardrails.redact()` scrubs
  email-like and long-numeric patterns from the message copy that gets written
  to the audit trail (`agents.py::process_message`), while the original content
  still reaches the tools that need it to do useful work (e.g. a support ticket
  still needs the real contact email) — sensitive patterns are hidden from the
  persisted/displayed record, not from the business action itself.

### Maintainability
- Tool registration is a single explicit call per tool
  (`self.registry.register(JiraTool())` etc. in `BusinessMessageAssistant.__init__`)
  against a common `BaseTool` contract — adding a tool means implementing
  `BaseTool` and registering it; no other code changes.
- Clear extension points are documented above (Scalability and Extension Points)
  for swapping mock tools, adding persistent memory, or replacing the
  classifier/planner with an LLM-backed implementation.
- `README.md` gives a new reviewer everything needed to run the project in
  under five minutes: setup, CLI demo, API mode with a sample request, and how
  to run the test suite.

## 6. Operational Considerations

### Access Model
- See "Security and Governance" (Section 4) for the full authentication and
  authorization model. Summary: local demo assumes a trusted invocation
  context (no auth enforced on `/triage` itself); role-based least-privilege
  enforcement happens per-request via `PolicyGuardrails.is_authorized`, keyed
  off the `role` field the caller supplies. A production deployment would add
  identity-provider-backed API authentication in front of this layer without
  changing the authorization model underneath it.

### Logging and Monitoring
- Structured in-memory events are available per request.
- Suggested production metrics:
  - requests by intent
  - approval-required rate
  - tool failure rate
  - duplicate suppression rate
  - mean handling latency

### Observability and Operations Diagram

```mermaid
graph LR
    Req["POST /triage"] --> Pipeline["Orchestrator pipeline"]
    Pipeline --> AL["AuditLogger\n(deque, maxlen=2000)"]
    Pipeline --> Results["all_results history\n(deque, maxlen=200)"]

    AL --> LogsEP["GET /logs\n(per-request or full trace)"]
    Results --> ResultsEP["GET /results\n(full cross-client history)"]
    Results --> Dashboard["Dashboard: Decision trail,\nConsolidated Logs, Summary Report"]

    Pipeline -. "unexpected exception" .-> Handler["Global exception handler\n(app.exception_handler)"]
    Handler --> ServerLog["Server-side logger.exception()\n(full stack trace, not exposed to client)"]
    Handler --> Safe500["Generic 500 response\n(no internal details leaked)"]

    LogsEP -. "future enhancement" .-> SIEM["SIEM / observability platform\n(out of scope for this assignment)"]

    style AL fill:#336273,stroke:#1f4552,color:#fff
    style Handler fill:#dc3535,stroke:#a82828,color:#fff
    style SIEM fill:#e9e9e9,stroke:#767676,color:#101010
```

*Figure 5: Two bounded in-memory stores back every observability surface; the global exception handler is the safety net for genuinely unexpected failures, sitting outside the normal per-step error handling.*

### Failure Handling
- Validation failures return failed result with actionable error.
- Tool failures produce partial-failure status and preserve successful steps.
- Unsupported calls are rejected by tool registry contract checks.

### Deployment Assumptions
- Local Python runtime, no cloud dependencies.
- Mock adapters can be swapped via registry for real integrations later.

### Scalability and Extension Points
- Add new tools via registry registration.
- Replace classifier/planner with LLM-backed components while preserving guardrails.
- Move memory/audit stores to persistent backends without changing orchestrator contract.

### Future Enhancements
- Human approval queue with callback endpoints.
- Policy-as-code integration.
- Pluggable semantic retrieval over enterprise document stores.
- Trace export to SIEM/observability platform.

### Production Message-Channel Integration (Out of Scope for This Assignment)

Today, `/triage` only accepts a direct HTTP POST — there is no live mailbox behind it, by design (the assignment requires mocked tools and no real credentials/enterprise access). A `tools/email_bridge.py` script is included as a **separate, non-graded** demonstration of the simplest real bridge: it polls a personal mailbox over IMAP using a free app password and forwards new mail to `/triage`. It intentionally uses only the Python standard library, so it needs no paid service.

For an actual production deployment, the ingestion layer would instead be push-based rather than polling, via one of:

| Option | Trigger mechanism | Needs |
|---|---|---|
| **Inbound-email webhook** (SendGrid/Mailgun/Postmark) | Provider parses incoming mail and POSTs it to an exposed webhook URL | A registered domain with MX records pointed at the provider; a publicly reachable endpoint; provider account (may require a paid tier past free-tier volume) |
| **Microsoft Graph API** (fits LTM's M365/Outlook environment) | Azure AD app registration subscribes to a mailbox's messages; Graph pushes change notifications to a webhook | Azure AD app registration, `Mail.Read` permission, tenant admin consent |
| **Teams/Slack event subscriptions** | Platform pushes new-message events to a registered bot endpoint | Bot/app registration in the target platform's admin console |

In every case, the adapter's only job is translating the platform-specific payload into the same `IncomingMessage` shape (`sender`, `subject`, `body`, `channel`, `role`) already accepted by `/triage` — the orchestrator, planner, guardrails, and tools underneath do not change. This is the same registry-based extension point already used for swapping mock Jira/SharePoint/Teams adapters for real ones.

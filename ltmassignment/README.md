# Business Message Triage Assistant

**Agentic AI Assistant Design & Build — Assessment Exercise for AI Engineer / Technical Lead / Architect**

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/framework-FastAPI-009485)
![Tests](https://img.shields.io/badge/tests-24%20passing-brightgreen)
![Status](https://img.shields.io/badge/status-local%20demo%2C%20no%20real%20credentials-lightgrey)

A rule-based, fully local agentic assistant that ingests business messages (email, Teams, or a
simulated channel), classifies intent, drafts an explicit plan before acting, executes mock
Jira/SharePoint/Teams tool calls, gates high-risk actions behind human approval, and returns a
concise summary of what was done, what needs approval, and what failed — with a live interactive
dashboard that demonstrates the full pipeline end to end.

## Table of Contents

- [Key Features](#key-features)
- [Architecture at a Glance](#architecture-at-a-glance)
- [Tech Stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Setup](#setup)
- [Running the Application](#running-the-application)
- [API Reference](#api-reference)
- [Testing](#testing)
- [Project Structure](#project-structure)
- [Assignment Coverage (FR-01 to FR-10)](#assignment-coverage-fr-01-to-fr-10)
- [Human-in-the-Loop Behavior](#human-in-the-loop-behavior)
- [Cost and Performance](#cost-and-performance)
- [Assumptions](#assumptions)
- [Known Limitations](#known-limitations)
- [Extension Guidance](#extension-guidance)
- [Optional: Real Email Bridge](#optional-real-email-bridge-not-part-of-the-graded-assignment)
- [License](#license)

## Key Features

- **Autonomous live demo** — the dashboard processes 12 seeded messages across 3 channels the moment the page loads, no manual setup required to see the whole pipeline in action.
- **Human-in-the-loop approval** — risky steps (destructive, external-recipient, unauthorized-role, sensitive-content) are held for explicit approval and only execute once a human clears them, live, from the dashboard.
- **Full decision trail** — every request is traceable end to end: intent classified, plan generated, approvals evaluated, tools executed, summary returned — all queryable via `GET /logs` / `GET /results` and rendered in the dashboard's "Decision trail" panel.
- **Zero external dependencies at runtime** — no LLM API, no real Jira/SharePoint/Teams credentials, no database; the entire system is one local Python process.
- **One-click verification** — the dashboard can re-run the full pytest suite and download a color-coded compliance report without leaving the browser.

## Architecture at a Glance

One orchestrator (`BusinessMessageAssistant`) coordinates 9 independently testable services. Full
diagrams (component, sequence, memory, approval, and observability flows) are in
[DESIGN.md](DESIGN.md); the pipeline in brief:

```mermaid
graph LR
    A[Ingest & validate] --> B[Duplicate check]
    B --> C[Classify intent]
    C --> D[Build plan]
    D --> E[Governance & approval gate]
    E --> F[Execute approved steps]
    F --> G[Build summary & acknowledge]
```

See [Architecture](#project-structure) below for the full component list, or
[DESIGN.md](DESIGN.md) Section 1 for the complete component diagram.

## Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | Type hints, one language across API and scripting |
| API framework | FastAPI + Uvicorn | Automatic request validation, free OpenAPI docs, async-ready |
| Validation | Pydantic v2 | Declarative schemas reject malformed input before business logic runs |
| Intent/planning | Deterministic rule-based Python (no LLM) | Reproducible, testable, zero AI inference cost — see [Cost and Performance](#cost-and-performance) |
| Frontend | Embedded HTML/CSS/vanilla JS dashboard | No build step, ships as one page from FastAPI |
| Storage | In-memory (bounded `dict`/`deque`) | Matches the assignment's mocked/no-real-credentials scope |
| Testing | pytest | 24 deterministic tests, no network calls |

Full rationale for every choice: see the "Requirement vs Implementation" report (Section 2).

## Prerequisites

- Python **3.11 or newer**
- `pip`
- Windows, macOS, or Linux (developed and verified on Windows)

## Quick Start

```bash
git clone <this-repo-url>
cd ltmassignment
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
python -m src.api
```

Then open **http://127.0.0.1:8080/dashboard** in a browser — the inbox starts processing
automatically. Interactive API docs are at **http://127.0.0.1:8080/docs**.

## Setup

1. Create and activate a Python virtual environment (see Quick Start above).
2. Install dependencies:
   ```bash
   pip install -r requirements.txt        # runtime: pydantic, fastapi, uvicorn
   pip install -r requirements-dev.txt     # dev/test-only: pytest, flake8, black, mypy, tox, coverage
   ```

## Running the Application

### API mode + dashboard (recommended)
```bash
python -m src.api
```
This starts Uvicorn on `127.0.0.1:8080` (the port is fixed in `src/api.py` so every link the
dashboard renders — `/docs`, self-refresh links — resolves correctly). Equivalently, for
auto-reload during development:
```bash
uvicorn src.api:app --host 127.0.0.1 --port 8080 --reload
```
Then visit:
- Dashboard: http://127.0.0.1:8080/dashboard
- Interactive API docs (Swagger UI): http://127.0.0.1:8080/docs

### CLI demo (no server needed)
```bash
python -m src.main
```
Processes 3 sample business messages through the full pipeline and prints the structured result
for each — satisfies FR-01's "at least three input messages" without starting a server.

### Example request
```json
POST /triage
{
  "message": {
    "sender": "ops@contoso.com",
    "role": "employee",
    "channel": "email",
    "subject": "Checkout outage",
    "body": "Please create a ticket for checkout API outage"
  },
  "approved_step_ids": []
}
```

## API Reference

8 routes total (6 GET, 2 POST). Full request/response schemas are auto-generated at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Liveness check |
| POST | `/triage` | Run one message through the full pipeline |
| GET | `/logs` | Raw audit trace (optionally filtered by `request_id`) |
| GET | `/results` | Full processed-message history (all clients, all statuses) |
| GET | `/memory` | Aggregate stats, reusable context, ticket counts |
| GET | `/dashboard` | The interactive dashboard |
| POST | `/run-tests` | Runs `pytest -q` server-side and returns the result |
| POST | `/reset` | Clears all in-memory state for a fresh demo run |

## Testing

```bash
pytest -q
```
24 tests (20 in `tests/test_agents.py`, 4 in `tests/test_tools.py`), fully deterministic — no
network calls, no flaky timing. Covers happy paths, edge cases, missing information, invalid tool
calls, and approval-required scenarios. Also runnable from the dashboard via "Run pytest suite"
with no terminal needed.

## Project Structure
```
ltmassignment/
├── README.md                    # this file — setup, run, test instructions
├── DESIGN.md                    # full design document (architecture, data flow, memory, security, operations)
├── ASSIGNMENT_TRACEABILITY.md   # requirement-by-requirement mapping to the actual assignment brief
├── conftest.py                  # adds repo root to sys.path so `from src...` imports resolve under pytest
├── requirements.txt             # runtime dependencies (pydantic, fastapi, uvicorn)
├── requirements-dev.txt         # dev/test-only tooling (pytest, flake8, black, mypy, tox, coverage)
├── src/
│   ├── __init__.py
│   ├── agents.py                 # BusinessMessageAssistant orchestrator — the single entry point
│   ├── api.py                    # FastAPI app: 8 routes + the embedded HTML/CSS/JS dashboard
│   ├── main.py                   # CLI demo: runs 3 sample messages through the pipeline, no server needed
│   ├── models.py                 # Pydantic request/response schemas (IncomingMessage, ProcessResult, ...)
│   ├── intent_classifier.py      # rule-based subject/body -> intent classification
│   ├── planner.py                # builds the explicit plan before any tool executes
│   ├── approval.py                # flags high-risk plan steps as approval-gated
│   ├── policies.py               # authorization map, sensitive-content rules, redaction utility
│   ├── memory_store.py           # duplicate-fingerprint cache, request history, reusable context
│   ├── observability.py          # structured, timestamped, per-request audit event trace
│   ├── tool_registry.py          # validates and dispatches tool_name+action against a declared contract
│   ├── exceptions.py             # typed exception hierarchy (ValidationError, ToolExecutionError, ...)
│   ├── assets/                   # LTM brand assets (logo SVG/PNG) used by the dashboard and reports
│   └── tools/
│       ├── base.py               # BaseTool contract every mock tool implements
│       ├── jira_tool.py          # mock Jira-like ticketing adapter
│       ├── sharepoint_tool.py    # mock SharePoint-like knowledge-base adapter
│       └── teams_tool.py         # mock Teams/Email-like notification adapter
├── tests/
│   ├── __init__.py
│   ├── test_agents.py            # 14 tests: end-to-end pipeline behavior across all FRs
│   └── test_tools.py             # 4 tests: tool adapters + registry contract enforcement
└── tools/
    ├── README.md                 # setup/usage notes for the optional email bridge
    └── email_bridge.py           # optional, NOT part of the graded assignment — see below
```

## Assignment Coverage (FR-01 to FR-10)

| ID | Requirement | How it's satisfied |
|---|---|---|
| FR-01 | Message ingestion | Structured payloads via `IncomingMessage`; 3 CLI samples + 12 dashboard samples across email/Teams/simulated |
| FR-02 | Intent classification | `IntentClassifier` — ticket creation, knowledge update, notification, clarification, no action |
| FR-03 | Planner | `Planner.build_plan()` exposes explicit steps before any execution |
| FR-04 | Tool execution | Mock Jira, SharePoint, Teams adapters via `ToolRegistry` |
| FR-05 | Human approval | `ApprovalManager` gates risky, external, sensitive, destructive, or ambiguous actions |
| FR-06 | Memory | `MemoryStore` — duplicate suppression + reusable context |
| FR-07 | Observability | `AuditLogger` — structured per-request event trace |
| FR-08 | Error handling | Typed exceptions for malformed input, tool failures, missing fields, duplicates |
| FR-09 | Response generation | Concise final summary: done / pending approval / failed |
| FR-10 | Responsible AI controls | Authorization checks, privacy redaction, hallucination-risk controls, full traceability |

Full evidence and validation mapping: [ASSIGNMENT_TRACEABILITY.md](ASSIGNMENT_TRACEABILITY.md).

## Human-in-the-Loop Behavior

- Steps marked risky are returned with `waiting_approval` and a reason.
- Re-submit the same request with `approved_step_ids` to execute approved steps.
- The dashboard's Approve button does this for you, live, in the browser.

## Cost and Performance

- **Zero marginal AI cost per request** — the classifier and planner are deterministic Python, so there is no LLM/API token cost in the hot path.
- **Measured latency** (this exact codebase, local benchmark): in-process mean 7.2 ms / p95 8.4 ms; real HTTP over loopback mean 18.6 ms / p95 33.2 ms. Single-process, non-concurrent — a correctness benchmark, not a load test.
- **Bounded memory** — every store (results, audit log, request history) is a capped `deque`, so footprint does not grow unbounded under sustained traffic.

Full methodology and numbers: see the "Requirement vs Implementation" report, Section 14.

## Assumptions

- This is a local simulation with mocked adapters.
- `@ltm.com` is treated as internal domain for notification policy.
- Role metadata is provided in request payload (`employee`, `knowledge_manager`, `ops_manager`).

## Known Limitations

- Rule-based intent classifier (no LLM).
- In-memory state only; no persistent database — all data resets on restart or `/reset`.
- Mock tools do not call real Jira/SharePoint/Teams APIs.
- Approval workflow is synchronous; no external queue/UI.
- Single-process only — running multiple workers for real concurrency would require moving `MemoryStore`/`AuditLogger` to a shared backend (e.g. Redis) first.

## Extension Guidance

- Replace mock tools through `ToolRegistry` without changing orchestration flow.
- Add persistent memory and audit sinks for production.
- Introduce policy-as-code and enterprise auth integrations.

## Optional: Real Email Bridge (Not Part of the Graded Assignment)

The assignment's Expected Outcome and NFRs explicitly scope this project to run **locally with
mocked/in-memory tool adapters and no real credentials or enterprise access** — no FR or NFR asks
for a live email/messaging integration, and none is required for FR-01 through FR-10.

`tools/email_bridge.py` is a separate, optional script that demonstrates what a real intake path
would look like: it polls a personal mailbox you own over IMAP (using a free app password, no paid
service) and forwards new mail to the running `/triage` endpoint. It is not imported by `src/`, is
not exercised by `pytest`, and is not required to satisfy any requirement in this assignment.

- Setup and usage: [tools/README.md](tools/README.md)
- What a real production integration (webhook/Microsoft Graph API) would look like instead: see "Production Message-Channel Integration" in [DESIGN.md](DESIGN.md#production-message-channel-integration-out-of-scope-for-this-assignment)

## License

This repository was created as an assessment submission (Agentic AI Assistant Design & Build) for
LTM. It is not published under an open-source license; all rights are reserved by the author for
the purposes of this submission unless the recipient organization states otherwise.

**Author:** Karthikeyan S

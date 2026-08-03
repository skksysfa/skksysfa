from __future__ import annotations

import base64
import logging
import subprocess
import sys
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from src.agents import BusinessMessageAssistant
from src.models import ProcessResult

logger = logging.getLogger("ai_assistant")

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = Path(__file__).resolve().parent / "assets"

LTM_LOGO_SVG = (ASSETS_DIR / "ltm-logo.svg").read_text(encoding="utf-8").strip()
_LNT_LOGO_BYTES = (ASSETS_DIR / "lnt-group-logo.png").read_bytes()
LNT_LOGO_DATA_URI = "data:image/png;base64," + base64.b64encode(_LNT_LOGO_BYTES).decode("ascii")

DASHBOARD_HTML = r'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>LTM Business Message Triage Dashboard</title>
  <style>
    :root {
      --ltm-carbon-80: #101010;
      --ltm-carbon-70: #151515;
      --ltm-carbon-60: #1a1a1a;
      --ltm-carbon-50: #333333;
      --ltm-carbon-40: #767676;
      --ltm-carbon-30: #a3a3a3;
      --ltm-carbon-20: #d1d1d1;
      --ltm-carbon-10: #e9e9e9;
      --ltm-white: #ffffff;
      --ltm-coral: #dc3535;
      --ltm-coral-light: #ff5e4f;
      --ltm-coral-dark: #a82828;
      --ltm-coral-bg: #ffdfdc;
      --ltm-aqua-1: #559bb5;
      --ltm-aqua-2: #336273;
      --ltm-olive-gold-1: #a9a467;
      --ltm-olive-gold-2: #7b7639;
      --ltm-lemon: #d7e57e;
      --page-bg: #f3f7fb;
      --font-stack: "ES Klarheit Grotesk", "Space Grotesk", "Inter", "Segoe UI", Arial, sans-serif;
    }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: var(--font-stack); background: var(--page-bg); color: var(--ltm-carbon-60); }
    .page { max-width: 1200px; margin: 0 auto; padding: 24px; }

    .hero-panel {
      background: linear-gradient(135deg, var(--ltm-carbon-80) 0%, var(--ltm-carbon-60) 55%, var(--ltm-carbon-70) 100%);
      border-radius: 18px; color: var(--ltm-white); padding: 18px 22px; margin-bottom: 16px;
      box-shadow: 0 18px 60px rgba(0,0,0,0.3); border: 1px solid rgba(255,255,255,0.08);
    }
    .hero-top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 14px; margin-bottom: 8px; }
    .lnt-logo-mark { height: 22px; width: auto; display: block; filter: brightness(0) invert(1); opacity: 0.92; }
    .hero-right-mini { display: inline-flex; flex-direction: column; align-items: flex-end; gap: 5px; }
    .ltm-logo-mark svg { height: 20px; width: auto; display: block; }
    .site-logo-title { flex: 1; margin: 0; text-align: center; font-weight: 800; font-size: 20px; color: var(--ltm-white); line-height: 1.2; padding: 0 16px; }
    .hero-tagline-small { margin: 0 0 8px; display: flex; align-items: center; justify-content: center; gap: 8px; color: var(--ltm-coral-light); font-size: 17px; letter-spacing: 0.01em; text-transform: none; font-weight: 800; }
    .hero-copy { margin: 0 auto; text-align: center; color: rgba(255,255,255,0.8); font-size: 13px; line-height: 1.6; max-width: none; white-space: nowrap; }
    .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ltm-carbon-40); box-shadow: 0 0 0 0 rgba(0,0,0,0); }
    .agent-badge { display: inline-flex; align-items: center; gap: 7px; font-size: 12px; font-weight: 700; padding: 5px 12px; border-radius: 999px; background: var(--page-bg); border: 1px solid var(--ltm-carbon-10); color: var(--ltm-carbon-40); }
    .agent-badge.running { color: #1e7d3a; background: #e9f7ee; border-color: #bfe8cc; }
    .agent-badge.running .dot { background: #2f9e44; box-shadow: 0 0 0 3px rgba(47,158,68,0.22); animation: pulse-green 1.8s infinite; }
    .agent-badge.stopped { color: var(--ltm-coral-dark); background: var(--ltm-coral-bg); border-color: #ffcdc6; }
    .agent-badge.stopped .dot { background: var(--ltm-coral); box-shadow: 0 0 0 3px rgba(220,53,53,0.2); }
    @keyframes pulse-green { 0% { box-shadow: 0 0 0 0 rgba(47,158,68,0.35); } 100% { box-shadow: 0 0 0 8px rgba(47,158,68,0); } }

    .card { background: var(--ltm-white); border-radius: 16px; border: 1px solid var(--ltm-carbon-10); box-shadow: 0 18px 60px rgba(16,16,16,0.05); padding: 24px; }
    .section { margin-bottom: 18px; }
    h1 { margin: 0; }
    h2 { margin: 0 0 6px; font-size: 19px; color: var(--ltm-carbon-60); }
    h3 { margin: 0 0 4px; font-size: 15px; color: var(--ltm-carbon-60); }
    p { margin: 0 0 14px; line-height: 1.65; color: var(--ltm-carbon-50); }
    label { display: block; margin-bottom: 6px; font-size: 12px; font-weight: 700; color: var(--ltm-carbon-40); text-transform: uppercase; letter-spacing: 0.04em; }
    input, select, textarea, button { width: 100%; font-family: var(--font-stack); font-size: 14px; border-radius: 10px; border: 1px solid var(--ltm-carbon-20); }
    input, select, textarea { padding: 12px 14px; margin-bottom: 14px; color: var(--ltm-carbon-60); }
    textarea { min-height: 100px; resize: vertical; }
    button.primary { background: linear-gradient(90deg, var(--ltm-coral), var(--ltm-coral-light)); color: var(--ltm-white); border: none; padding: 13px 16px; cursor: pointer; font-weight: 700; transition: filter 0.15s ease, transform 0.15s ease; }
    button.secondary { background: linear-gradient(90deg, var(--ltm-aqua-2), var(--ltm-aqua-1)); color: var(--ltm-white); border: none; padding: 13px 16px; cursor: pointer; font-weight: 700; transition: filter 0.15s ease, transform 0.15s ease; }
    button.ghost { background: var(--ltm-white); color: var(--ltm-carbon-60); border: 1px solid var(--ltm-carbon-20); padding: 8px 12px; font-weight: 700; font-size: 12px; cursor: pointer; width: auto; }
    button:hover { filter: brightness(1.06); transform: translateY(-1px); }
    .button-row { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-top: 4px; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    pre { background: var(--page-bg); border: 1px solid var(--ltm-carbon-10); border-radius: 12px; padding: 14px; overflow-x: auto; white-space: pre-wrap; word-break: break-word; font-size: 12.5px; color: var(--ltm-carbon-60); max-height: 260px; }
    .footer { margin-top: 22px; font-size: 12px; color: var(--ltm-carbon-40); text-align: center; }
    .note { font-size: 12px; color: var(--ltm-carbon-40); margin-top: 8px; }

    .stat-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; }
    .status-header-right { display: inline-flex; align-items: center; gap: 12px; }
    .stat-tile { border: 1px solid var(--ltm-carbon-10); border-radius: 14px; padding: 16px; background: var(--page-bg); text-align: center; }
    .stat-tile .stat-label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--ltm-carbon-40); font-weight: 700; margin-bottom: 6px; }
    .stat-tile .stat-value { font-size: 22px; font-weight: 800; color: var(--ltm-carbon-60); }
    .stat-tile .stat-value.aqua { color: var(--ltm-aqua-2); }
    .stat-tile .stat-value.coral { color: var(--ltm-coral); }
    .stat-link { display: inline-block; margin-top: 6px; font-size: 11px; color: var(--ltm-aqua-2); text-decoration: none; }
    .stat-link:hover { text-decoration: underline; }
    .stat-tile .stat-value.olive { color: var(--ltm-olive-gold-2); }

    .fr-grid { display: grid; grid-template-columns: 1fr; gap: 14px; margin-top: 14px; }
    .fr-card { border: 1px solid var(--ltm-carbon-10); border-radius: 14px; padding: 16px; background: var(--page-bg); }
    .fr-card-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 6px; }
    .fr-config-note { font-size: 11.5px; color: var(--ltm-olive-gold-2); background: #f6f2df; border-radius: 8px; padding: 8px 10px; margin-bottom: 8px; }
    .fr-insight-panel { font-size: 12px; color: var(--ltm-coral-dark); background: var(--ltm-coral-bg); border-radius: 8px; padding: 10px 12px; margin-bottom: 10px; }
    .fr-insight-line { margin-bottom: 4px; }
    .fr-insight-line:last-child { margin-bottom: 0; }
    .fr-insight-line strong { color: var(--ltm-coral-dark); }
    .fr-log-filters { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 10px; }
    .fr-log-filters .fr-field-sm { width: auto; min-width: 130px; }
    .fr-log-search { min-width: 220px; flex: 1 1 220px; }
    .fr-log-filter-count { font-size: 11.5px; color: var(--ltm-carbon-40); margin-left: auto; white-space: nowrap; }
    .fr-io-label { font-size: 11px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; color: var(--ltm-carbon-40); margin-bottom: 4px; }
    .fr-input-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .fr-input-grid-3 { grid-template-columns: 1fr 1fr 1fr; }
    .fr-table-wrap { overflow-x: auto; margin-bottom: 10px; border: 1px solid var(--ltm-carbon-10); border-radius: 10px; }
    .fr-message-table { width: 100%; border-collapse: collapse; font-size: 12px; min-width: 760px; }
    .fr-message-table th { text-align: center; font-size: 10.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.03em; color: var(--ltm-carbon-40); background: var(--page-bg); padding: 8px 8px; border-bottom: 1px solid var(--ltm-carbon-10); white-space: nowrap; }
    .fr-message-table td { padding: 6px 8px; vertical-align: top; text-align: center; border-bottom: 1px solid var(--ltm-carbon-10); }
    .fr-message-table tr:last-child td { border-bottom: none; }
    .fr-message-table tr:nth-child(even) td { background: rgba(0,0,0,0.015); }
    .fr-field-sm { width: 100%; padding: 5px 7px; border-radius: 6px; border: 1px solid var(--ltm-carbon-20); font-size: 12px; font-family: var(--font-stack); background: var(--ltm-white); color: var(--ltm-carbon-60); }
    .fr-msg-picker { min-width: 240px; font-weight: 400; }
    .fr-message-table [id^="fr-row-pill-"] { font-weight: 400; }
    .fr-slot-td { vertical-align: top; }
    .fr-body-sm { min-height: 40px; resize: vertical; min-width: 140px; }
    .fr-time-cell { font-size: 12px; color: var(--ltm-carbon-40); white-space: nowrap; }
    .fr-message-table td.fr-analysis-cell { min-width: 180px; font-size: 12px; text-align: left; }
    .fr-analyser-row td.fr-analysis-cell { background: var(--page-bg); }
    .fr-message-table td.fr-intent-cell { font-size: 12px; white-space: nowrap; }
    .fr-message-table td.fr-sender-cell { min-width: 170px; }
    .fr-message-table td.fr-sender-cell > *:not(:last-child) { margin-bottom: 4px; }
    .fr-message-table td.fr-message-cell { min-width: 160px; font-size: 12px; text-align: left; }
    .fr-log-table { font-size: 11px; min-width: 1150px; }
    .fr-log-table td { text-align: left; vertical-align: top; }
    .ai-intent-line { margin-bottom: 2px; }
    .ai-outcome-line { color: var(--ltm-carbon-50); margin-bottom: 4px; }
    .pill-sm { padding: 3px 9px; font-size: 10px; }
    .fr-result-divider { border: none; border-top: 1px dashed var(--ltm-carbon-10); margin: 12px 0; }
    .fr-field-label { display: block; font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--ltm-carbon-40); margin: 8px 0 4px; }
    .fr-field { width: 100%; padding: 9px 11px; border-radius: 8px; border: 1px solid var(--ltm-carbon-20); font-size: 13px; margin-bottom: 4px; background: var(--ltm-white); color: var(--ltm-carbon-60); font-family: var(--font-stack); }
    .fr-body { min-height: 64px; resize: vertical; }
    .fr-result { background: var(--ltm-white); border: 1px solid var(--ltm-carbon-10); border-radius: 10px; padding: 14px; font-size: 13px; }
    .result-summary { font-size: 13px; color: var(--ltm-carbon-50); margin-bottom: 4px; }
    .result-block-title { font-size: 11px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.04em; color: var(--ltm-carbon-40); margin: 12px 0 4px; }
    .result-list { margin: 0; padding-left: 18px; font-size: 13px; color: var(--ltm-carbon-60); }
    .result-list li { margin-bottom: 6px; }
    .result-list-warn li { color: var(--ltm-aqua-2); }
    .result-list-error li { color: var(--ltm-coral-dark); }
    .fr-plan-table th, .fr-plan-table td { text-align: left; }
    .fr-plan-table th:first-child, .fr-plan-table td:first-child { text-align: center; width: 32px; }
    .fr-plan-table td.fr-plan-step-desc { min-width: 220px; }
    .fr-plan-table td.fr-plan-tool-cell { font-weight: 800; color: var(--ltm-coral-dark); white-space: nowrap; }
    .fr-plan-outcome-detail { font-size: 11px; color: var(--ltm-carbon-40); margin-top: 3px; }
    .fr-status-reason { font-size: 11px; color: var(--ltm-carbon-40); margin-top: 4px; max-width: 220px; }
    .fr-approval-tag { font-size: 10px; color: var(--ltm-carbon-40); font-style: italic; white-space: nowrap; }
    .fr-plan-group-row th { text-align: center; border-bottom: 1px solid var(--ltm-carbon-10); }
    .fr-plan-group-th { background: var(--ltm-coral-bg); color: var(--ltm-coral-dark); }
    .fr-exec-group-th { background: #e7f1f5; color: var(--ltm-aqua-2); }
    .fr-detail-table td { text-align: left; vertical-align: top; }
    .fr-detail-table td.fr-detail-label { font-weight: 800; font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.03em; color: var(--ltm-carbon-40); width: 120px; white-space: nowrap; }
    .fr-detail-table td.fr-detail-value { font-size: 12.5px; color: var(--ltm-carbon-60); }
    .fr-coverage-table { min-width: 1100px; }
    .fr-coverage-table th { font-size: 9.5px; white-space: normal; }
    .fr-coverage-table td { text-align: left; font-size: 11.5px; min-width: 100px; }
    .fr-raw { margin-top: 12px; }
    .fr-raw summary { cursor: pointer; font-size: 11px; color: var(--ltm-carbon-40); font-weight: 700; }
    .fr-raw pre { margin-top: 8px; max-height: 200px; }
    .result-error { color: var(--ltm-coral-dark); font-weight: 700; }
    .result-pending { color: var(--ltm-carbon-40); font-style: italic; }
    .pill { display: inline-block; border-radius: 999px; padding: 4px 11px; font-size: 11px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.03em; }
    .pill.pending { background: var(--ltm-carbon-10); color: var(--ltm-carbon-50); }
    .pill.completed { background: #eef3e0; color: var(--ltm-olive-gold-2); }
    .pill.waiting_approval, .pill.needs_clarification { background: #e7f1f5; color: var(--ltm-aqua-2); }
    .pill.failed, .pill.partial_failure { background: var(--ltm-coral-bg); color: var(--ltm-coral-dark); }
    .pill.duplicate_suppressed { background: #f6f2df; color: var(--ltm-olive-gold-2); }

    table { width: 100%; border-collapse: collapse; margin-top: 14px; font-size: 13px; }
    th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--ltm-carbon-10); }
    th { color: var(--ltm-carbon-40); text-transform: uppercase; font-size: 11px; letter-spacing: 0.04em; }

    @media (max-width: 900px) { .grid, .button-row, .fr-grid, .fr-input-grid { grid-template-columns: 1fr; } .stat-grid { grid-template-columns: 1fr 1fr; } .hero-copy { white-space: normal; } }
  </style>
</head>
<body>
  <div class="page">
    <div class="hero-panel">
      <div class="hero-top">
        <img class="lnt-logo-mark" src="__LNT_LOGO_URI__" alt="L&amp;T Group of Companies" />
        <h1 class="site-logo-title">Business Message Triage Assistant</h1>
        <div class="hero-right-mini">
          <span class="ltm-logo-mark">__LTM_LOGO_SVG__</span>
        </div>
      </div>
      <div class="hero-tagline-small">It's time to Outcreate with LTM</div>
      <p class="hero-copy">This dashboard demonstrates the agentic Business Message Triage Assistant end to end &mdash; send a message, review the plan and guardrails, and validate FR-01&ndash;FR-10 live.</p>
    </div>

    <div class="card section">
      <div class="fr-card-head" style="margin-bottom: 6px;">
        <h2 style="margin:0;">Summary Status</h2>
        <div class="status-header-right">
          <a class="stat-link" href="http://127.0.0.1:8080/docs" target="_blank" rel="noopener" style="margin:0;">FastAPI: 127.0.0.1:8080/docs</a>
          <div class="agent-badge" id="agent-badge"><span class="dot" id="agent-dot"></span><span id="agent-badge-text">Checking...</span></div>
        </div>
      </div>
      <div class="stat-grid">
        <div class="stat-tile">
          <div class="stat-label">Received</div>
          <div class="stat-value aqua" id="stat-received">0</div>
        </div>
        <div class="stat-tile">
          <div class="stat-label">Processed</div>
          <div class="stat-value olive" id="stat-processed">0</div>
        </div>
        <div class="stat-tile">
          <div class="stat-label">Pending</div>
          <div class="stat-value coral" id="stat-pending">0</div>
        </div>
        <div class="stat-tile">
          <div class="stat-label">Open</div>
          <div class="stat-value" id="stat-open">0</div>
        </div>
        <div class="stat-tile">
          <div class="stat-label">Closed</div>
          <div class="stat-value" id="stat-closed">0</div>
        </div>
      </div>
      <div class="fr-config-note" id="reusable-context-note" style="margin-top: 10px; margin-bottom: 0;">Reusable context (FR-06 Memory): none stored yet.</div>
      <button class="ghost" id="summary-report-button" style="width:auto; padding: 10px 18px; margin-top: 10px;" title="Resets, re-runs every FR-01 to FR-10 scenario fresh, then downloads one Excel-compatible report covering all of them, color-coded by risk (red=rejected, amber=hold for approval, yellow=pending, green=clear).">Download Summary Report</button>
    </div>

    <div class="card section">
      <div class="fr-grid" id="fr-grid"></div>
    </div>

    <div class="card section">
      <h2>Test suite</h2>
      <p>Runs the local assignment test suite (<code>pytest -q</code>) on the server and returns the summary output.</p>
      <button class="secondary" id="run-tests-button" style="width:auto; padding: 10px 18px;">Run pytest suite</button>
      <button class="ghost" id="reset-demo-button" style="width:auto; padding: 10px 18px; margin-left: 8px;" title="Clears server-side memory (duplicate history, tickets, articles) and the on-page logs, so every message processes fresh again.">Reset demo data</button>
      <h3 style="margin-top: 14px;">Pytest output</h3>
      <pre id="test-output">No tests run yet.</pre>
    </div>

    <div class="footer">If the dashboard page appears stale, refresh the browser or re-open <a href="http://127.0.0.1:8080/dashboard" style="color: var(--ltm-aqua-2);">http://127.0.0.1:8080/dashboard</a>.</div>
  </div>

  <script>
    const frScenarios = [
      { id: 'FR-01', title: 'Message ingestion', hint: 'Autonomously ingests, analyses, and replies to every message &mdash; including classifying intent into all five outcomes (ticket creation, knowledge update, notification, clarification, no action) &mdash; processed on load and after every edit, nothing to click.', autonomous: true, channelDrivesContent: true, showIntent: true,
        messages: [
          { sender: 'karthikeyan.s2@ltm.com', role: 'employee', channel: 'email', subject: 'Checkout outage', body: 'Please create a ticket for checkout API outage affecting all customers.' },
          { sender: 'knowledge.manager@ltm.com', role: 'knowledge_manager', channel: 'simulated', subject: 'Publish incident response runbook', body: 'Please publish the incident response runbook to the knowledge base.' },
          { sender: 'karthikeyan.s2@ltm.com', role: 'employee', channel: 'simulated', subject: 'Notify support team', body: 'Notify support.team@ltm.com that the payment service is back online.' },
          { sender: 'it.support@ltm.com', role: 'employee', channel: 'teams', subject: 'VPN access request', body: 'Please create a ticket to restore VPN access for a new remote employee.' },
          { sender: 'karthikeyan.s2@ltm.com', role: 'employee', channel: 'simulated', subject: 'Quick question', body: 'Not sure who owns this, can you check?' },
          { sender: 'karthikeyan.s2@ltm.com', role: 'employee', channel: 'simulated', subject: 'Thanks', body: 'Thanks for the quick turnaround yesterday, everything looks good now.' },
          { sender: 'karthikeyan.s2@ltm.com', role: 'ops_manager', channel: 'email', subject: 'Remove old duplicate ticket', body: 'Please delete the old duplicate ticket immediately, it is no longer needed and should be cleaned up.' },
          { sender: 'karthikeyan.s2@ltm.com', role: 'employee', channel: 'email', subject: 'Great work', body: 'Great work on the release last night, no further action needed from our side.' },
          { sender: 'karthikeyan.s2@ltm.com', role: 'employee', channel: 'teams', subject: 'Alert external vendor', body: 'Please notify vendor.support@partnerco.com that the scheduled maintenance is now complete.' },
          { sender: 'it.support@ltm.com', role: 'employee', channel: 'teams', subject: 'Update onboarding checklist', body: 'Please publish the updated onboarding checklist article to the knowledge base for the team.' },
          { sender: 'it.support@ltm.com', role: 'employee', channel: 'teams', subject: 'Missing details ticket', body: '' },
          { sender: 'knowledge.manager@ltm.com', role: 'knowledge_manager', channel: 'email', subject: '', body: 'Please publish this policy update to the knowledge base, tool failure demo.' },
        ] },
      { id: 'FR-02', title: 'Intent classification', hidden: true, hint: 'The agent reads the subject and body itself and decides what the message actually needs — a ticket, a knowledge update, a notification, a clarifying question, or nothing at all — without a human sorting it first. Five sample messages below show all five outcomes side by side, processed automatically on load and after every edit.', autonomous: true,
        messages: [
          { sender: 'karthikeyan.s2@ltm.com', role: 'employee', channel: 'simulated', subject: 'Checkout outage', body: 'Please create a ticket for checkout API outage affecting all customers.' },
          { sender: 'knowledge.manager@ltm.com', role: 'knowledge_manager', channel: 'simulated', subject: 'Publish incident runbook', body: 'Please publish the incident response runbook to the knowledge base.' },
          { sender: 'karthikeyan.s2@ltm.com', role: 'employee', channel: 'simulated', subject: 'Notify support team', body: 'Please notify the support team that the payment service is back online.' },
          { sender: 'karthikeyan.s2@ltm.com', role: 'employee', channel: 'simulated', subject: 'Quick question', body: 'Not sure who owns this, can you check?' },
          { sender: 'karthikeyan.s2@ltm.com', role: 'employee', channel: 'simulated', subject: 'Thanks', body: 'Thanks for the quick turnaround yesterday, everything looks good now.' },
        ] },
      { id: 'FR-03', title: 'Planner', hidden: true, hint: 'Before touching a single tool, the agent writes down exactly what it is about to do and in what order — so a human can review the plan itself, not just the outcome, before any action is taken.',
        message: { sender: 'karthikeyan.s2@ltm.com', role: 'employee', subject: 'Checkout outage', body: 'Please create a ticket for checkout API outage affecting all customers.' } },
      { id: 'FR-04', title: 'Tool execution', hidden: true, hint: 'The agent actually calls the mock Jira and SharePoint systems itself — searching existing knowledge and opening a ticket — the same way it would call the real enterprise tools in production.',
        message: { sender: 'karthikeyan.s2@ltm.com', role: 'employee', subject: 'Checkout outage', body: 'Please create a ticket for checkout API outage affecting all customers.' } },
      { id: 'FR-05', title: 'Human approval', hidden: true, hint: 'Whenever a request is destructive — closing or deleting something — the agent stops itself short and waits for a human to approve before doing anything irreversible.',
        message: { sender: 'karthikeyan.s2@ltm.com', role: 'ops_manager', subject: 'Old onboarding ticket', body: 'Please delete the old onboarding ticket, it is a duplicate and no longer needed.' } },
      { id: 'FR-06', title: 'Memory & duplicate detection', hidden: true, hint: 'The agent remembers every request it has already handled, so if the exact same message arrives twice — a retry, a resend — it recognizes that and skips redoing the work instead of creating a second ticket.', repeat: true,
        message: { sender: 'karthikeyan.s2@ltm.com', role: 'employee', subject: 'Checkout outage', body: 'Please create a ticket for checkout API outage affecting all customers.' } },
      { id: 'FR-07', title: 'Observability', hidden: true, hint: 'Every decision the agent makes — what it classified the message as, what it planned, which tools it called — is captured as a timestamped trail tied to that one request, so any outcome can be traced back to exactly why it happened.', showTrace: true,
        message: { sender: 'karthikeyan.s2@ltm.com', role: 'employee', subject: 'Checkout outage', body: 'Please create a ticket for checkout API outage affecting all customers.' } },
      { id: 'FR-08', title: 'Error handling', hidden: true, hint: 'When a message is missing required information, the agent does not crash or hang — it rejects that one message cleanly, explains what went wrong in plain language, and moves on.',
        message: { sender: 'karthikeyan.s2@ltm.com', subject: 'Missing body' } },
      { id: 'FR-09', title: 'Response generation', hidden: true, hint: 'Instead of leaving you to read raw logs, the agent writes its own one-line summary of what happened — what got done, what is waiting on a human, what failed — and sends that back to the person who asked.',
        message: { sender: 'karthikeyan.s2@ltm.com', role: 'employee', subject: 'Checkout outage', body: 'Please create a ticket for checkout API outage affecting all customers.' } },
      { id: 'FR-10', title: 'Responsible AI controls', hidden: true, hint: 'The agent checks who is asking and where the message is going before it acts — gating anything headed to an address outside the company — so nothing risky goes out on its own authority.',
        message: { sender: 'karthikeyan.s2@ltm.com', role: 'employee', subject: 'Notify support team', body: 'Please notify partner.contact@gmail.com that the payment service is back online.' } },
    ];

    const addressBook = [
      { name: 'Karthikeyan S (You)', email: 'karthikeyan.s2@ltm.com', role: 'employee', channel: 'simulated',
        sample: { subject: 'Checkout outage', body: 'Please create a ticket for checkout API outage affecting all customers.' } },
      { name: 'Ops Manager', email: 'ops.manager@ltm.com', role: 'ops_manager', channel: 'email',
        sample: { subject: 'Old onboarding ticket', body: 'Please delete the old onboarding ticket, it is a duplicate and no longer needed.' } },
      { name: 'Knowledge Manager', email: 'knowledge.manager@ltm.com', role: 'knowledge_manager', channel: 'email',
        sample: { subject: 'Publish incident runbook', body: 'Please publish the incident response runbook to the knowledge base.' } },
      { name: 'IT Support Desk', email: 'it.support@ltm.com', role: 'employee', channel: 'simulated',
        sample: { subject: 'Notify support team', body: 'Please notify the support team that the payment service is back online.' } },
      { name: 'External Partner (Gmail)', email: 'partner.contact@gmail.com', role: 'employee', channel: 'email',
        sample: { subject: 'Partner status request', body: 'Could you notify partner.contact@gmail.com with the latest payment service status?' } },
    ];

    function escapeHtml(value) {
      return String(value ?? '').replace(/[&<>"']/g, (c) => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
      }[c]));
    }

    function debounce(fn, delay) {
      let timer = null;
      return (...args) => {
        clearTimeout(timer);
        timer = setTimeout(() => fn(...args), delay);
      };
    }

    const scenarioRequestMeta = {};

    function trackRequestMeta(scenarioId, message, result) {
      if (!result || !result.request_id) return;
      if (result.status === 'duplicate_suppressed') return;
      const store = scenarioRequestMeta[scenarioId] || (scenarioRequestMeta[scenarioId] = {});
      store[result.request_id] = {
        sender: message.sender,
        channel: result.channel,
        subject: message.subject,
        intent: result.intent,
        status: result.status,
        summary: result.summary,
        messageId: result.message_id,
        timestamp: result.received_at || new Date().toISOString(),
        result,
      };
    }

    function buildFrequencyInsights(scenarioId) {
      const metaMap = scenarioRequestMeta[scenarioId] || {};
      const metas = Object.values(metaMap);
      if (!metas.length) {
        return '<div class="fr-insight-line">No messages processed yet &mdash; nothing to analyse.</div>';
      }

      const intentCounts = {};
      const statusCounts = {};
      metas.forEach((m) => {
        if (m.intent) intentCounts[m.intent] = (intentCounts[m.intent] || 0) + 1;
        if (m.status) statusCounts[m.status] = (statusCounts[m.status] || 0) + 1;
      });

      const topIntent = Object.entries(intentCounts).sort((a, b) => b[1] - a[1])[0];
      const riskyStatuses = ['waiting_approval', 'needs_clarification', 'failed', 'partial_failure'];
      const riskyCount = riskyStatuses.reduce((sum, s) => sum + (statusCounts[s] || 0), 0);

      const lines = [];
      if (topIntent && topIntent[1] > 1) {
        lines.push(`Most frequent request type: <strong>${escapeHtml(topIntent[0])}</strong> (${topIntent[1]} of ${metas.length}) &mdash; consider a dedicated fast-path or template for it.`);
      }
      if (riskyCount > 0) {
        lines.push(`<strong>${riskyCount}</strong> of ${metas.length} request(s) need attention right now (pending approval, clarification, or failed) &mdash; review those rows first.`);
      }
      if (!lines.length) {
        lines.push('No repeat patterns yet &mdash; every request so far is distinct.');
      }
      return lines.map((l) => `<div class="fr-insight-line">${l}</div>`).join('');
    }

    function extractSenderFromResult(result) {
      const receivedEvent = (result.trace || []).find((e) => e.event === 'request_received');
      const message = receivedEvent && receivedEvent.data && receivedEvent.data.message;
      return (message && message.sender) || 'n/a';
    }

    function extractSubjectFromResult(result) {
      const receivedEvent = (result.trace || []).find((e) => e.event === 'request_received');
      const message = receivedEvent && receivedEvent.data && receivedEvent.data.message;
      return (message && message.subject) || '(no subject)';
    }

    const FR_DEFINITIONS = [
      { id: 'FR-01', label: 'Message Ingestion', expected: 'Accept at least three input messages representing email or business requests.' },
      { id: 'FR-02', label: 'Intent Classification', expected: 'Classify requests into ticket creation, knowledge update, notification, clarification, or no action.' },
      { id: 'FR-03', label: 'Planner', expected: 'Generate a plan before action execution and expose planned steps for review.' },
      { id: 'FR-04', label: 'Tool Execution', expected: 'Implement mock tools for Jira, SharePoint and Teams actions.' },
      { id: 'FR-05', label: 'Human Approval', expected: 'Require approval for high-risk, external, destructive, sensitive or ambiguous actions.' },
      { id: 'FR-06', label: 'Memory', expected: 'Persist short-term task state and optionally reusable context across interactions.' },
      { id: 'FR-07', label: 'Observability', expected: 'Log request ID, intent, plan, tool calls, status, exceptions and decision points.' },
      { id: 'FR-08', label: 'Error Handling', expected: 'Handle malformed inputs, tool failures, missing fields and duplicate requests gracefully.' },
      { id: 'FR-09', label: 'Response Generation', expected: 'Return a concise final summary describing what was done, what needs approval and what failed.' },
      { id: 'FR-10', label: 'Responsible AI Controls', expected: 'Include guardrails for privacy, authorization, hallucination risk and traceability.' },
    ];

    async function generateSummaryReport() {
      const btn = document.getElementById('summary-report-button');
      const originalText = btn.textContent;
      btn.disabled = true;
      btn.textContent = 'Generating...';
      try {
        // Guarantee complete, fresh coverage of FR-01 through FR-10 before reporting,
        // regardless of whatever state the dashboard was left in.
        await fetch('/reset', { method: 'POST' });
        Object.keys(scenarioRequestMeta).forEach((key) => delete scenarioRequestMeta[key]);
        Object.keys(scenarioLogRowsCache).forEach((key) => delete scenarioLogRowsCache[key]);
        await runScenario('FR-01');
        await runHiddenScenarioCoverage();

        const testResponse = await fetch('/run-tests', { method: 'POST' });
        const testResult = await testResponse.json();

        const resultsResponse = await fetch('/results');
        const resultsData = await resultsResponse.json();
        const rows = resultsData.results
          .filter((r) => r.status !== 'duplicate_suppressed')
          .map((r) => ({
            result: r,
            cells: frCoverageCells(r),
            sender: extractSenderFromResult(r),
            subject: extractSubjectFromResult(r),
          }));

        const channelCounts = {};
        rows.forEach((r) => {
          const ch = r.result.channel || 'n/a';
          channelCounts[ch] = (channelCounts[ch] || 0) + 1;
        });

        const rowRiskClass = (result) => {
          if (result.status === 'failed') return 'row-rejected';
          if (result.status === 'waiting_approval') return 'row-hold';
          if (result.status === 'needs_clarification') return 'row-pending';
          return 'row-ok';
        };

        // Columns holding short IDs/codes read better centered; free-text columns stay left-aligned.
        const centeredCols = new Set(['#', 'Message ID', 'Channel']);
        const dataHeader = ['#', 'Message ID', 'Sender', 'Subject', 'Channel', 'Intent', 'Status', ...FR_DEFINITIONS.map((fr) => `${fr.id} ${fr.label}`)];
        const headerHtml = dataHeader.map((h) =>
          `<th align="center" style="text-align:center;">${escapeHtml(h)}</th>`
        ).join('');
        const bodyRows = rows.map((row, i) => {
          const messageId = row.result.message_id ? row.result.message_id.toUpperCase() : 'n/a';
          const channelLabel = CHANNEL_LABELS[row.result.channel] || row.result.channel || 'n/a';
          const intentLabel = row.result.intent ? humanizeIntent(row.result.intent) : 'n/a';
          const statusLabelText = humanizeStatusForResult(row.result);
          const frValues = row.cells.map(([, value]) => htmlToPlainText(value));
          const values = [i + 1, messageId, row.sender, row.subject, channelLabel, intentLabel, statusLabelText, ...frValues];
          const cellsHtml = values.map((v, colIndex) => {
            const centered = centeredCols.has(dataHeader[colIndex]);
            return `<td${centered ? ' align="center" style="text-align:center;"' : ''}>${escapeHtml(v)}</td>`;
          }).join('');
          return `<tr class="${rowRiskClass(row.result)}">${cellsHtml}</tr>`;
        }).join('');

        const legendRows = [
          ['#f8d7da', 'Rejected', 'validation/tool failure'],
          ['#ffe5cc', 'Hold', 'waiting human approval (high-risk/destructive/external/unauthorized/sensitive)'],
          ['#fff3cd', 'Pending', 'needs clarification'],
          ['#d4edda', 'Completed / Approved', 'auto or human approved \u2014 no anomaly'],
        ].map(([color, label, desc]) =>
          `<tr><td bgcolor="${color}" style="background:${color}; width:22px;">&nbsp;</td><td><b>${escapeHtml(label)}</b></td><td>${escapeHtml(desc)}</td></tr>`
        ).join('');

        const html = `<!doctype html>
<html><head><meta charset="utf-8">
<style>
  body { font-family: Calibri, Arial, sans-serif; font-size: 11pt; color: #222; }
  h2 { margin-bottom: 4px; }
  h3 { margin: 14px 0 4px 0; }
  table { border-collapse: collapse; }
  .info-table td { border: none; padding: 2px 6px 2px 0; }
  .legend-table td { border: 1px solid #999; padding: 3px 8px; }
  .data-table { width: 100%; margin-top: 12px; }
  .data-table th, .data-table td { border: 1px solid #999; padding: 4px 8px; text-align: left; vertical-align: top; font-size: 10pt; }
  .data-table th { background: #2c3e50; color: #fff; }
  .row-rejected { background: #f8d7da; }
  .row-hold { background: #ffe5cc; }
  .row-pending { background: #fff3cd; }
  .row-ok { background: #d4edda; }
</style></head>
<body>
<h2>Business Message Triage Assistant \u2014 Requirement Coverage Report</h2>
<h3>Legend</h3>
<table class="legend-table">${legendRows}</table>
<h3>Overview</h3>
<table class="info-table">
  <tr><td><b>Generated</b></td><td>${escapeHtml(new Date().toLocaleString())}</td></tr>
  <tr><td><b>Automated test suite (pytest)</b></td><td>${testResult.success ? 'PASS' : 'FAIL'} (return code ${testResult.return_code})</td></tr>
  <tr><td><b>Total messages evaluated</b></td><td>${rows.length}</td></tr>
  <tr><td><b>Channel breakdown</b></td><td>${escapeHtml(Object.entries(channelCounts).map(([c, n]) => `${CHANNEL_LABELS[c] || c} = ${n}`).join('; ') || 'n/a')}</td></tr>
</table>
<table class="data-table">
  <thead><tr>${headerHtml}</tr></thead>
  <tbody>${bodyRows}</tbody>
</table>
</body></html>`;

        const blob = new Blob([html], { type: 'application/vnd.ms-excel;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-');
        const link = document.createElement('a');
        link.href = url;
        link.download = `requirement-coverage-report-${stamp}.xls`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(url);

        document.getElementById('test-output').textContent =
          `Summary report downloaded (${rows.length} messages across FR-01 to FR-10, color-coded by risk). Pytest: ${testResult.success ? 'PASS' : 'FAIL'}.`;
      } catch (err) {
        alert(`Failed to generate report: ${err.message}`);
      } finally {
        btn.disabled = false;
        btn.textContent = originalText;
      }
    }

    async function fetchScenarioLogRows(scenarioId) {
      // Pulls from the server's full result history (/results), not just what this
      // browser tab sent, so every message the server has ever processed - from any
      // client - shows up here. Duplicates are excluded since they're not new activity.
      const response = await fetch('/results');
      const data = await response.json();
      return data.results
        .filter((result) => result.status !== 'duplicate_suppressed')
        .map((result) => ({
          timestamp: result.received_at || new Date().toISOString(),
          channel: result.channel || 'n/a',
          intent: result.intent || 'n/a',
          status: result.status || 'n/a',
          sender: extractSenderFromResult(result),
          cells: frCoverageCells(result),
        }))
        .sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));
    }

    function htmlToPlainText(html) {
      return String(html ?? '')
        .replace(/<[^>]+>/g, ' ')
        .replace(/&mdash;/g, '—')
        .replace(/&middot;/g, '·')
        .replace(/&amp;/g, '&')
        .replace(/\s+/g, ' ')
        .trim();
    }

    const scenarioLogRowsCache = {};

    function uniqueSorted(values) {
      return Array.from(new Set(values.filter((v) => v !== undefined && v !== null && v !== '')))
        .sort((a, b) => String(a).localeCompare(String(b)));
    }

    function populateLogFilterOptions(scenarioId, rows) {
      const specs = [
        { field: 'channel', placeholder: 'All channels', display: (v) => CHANNEL_LABELS[v] || v },
        { field: 'intent', placeholder: 'All intents', display: (v) => humanizeIntent(v) },
        { field: 'status', placeholder: 'All statuses', display: (v) => humanizeStatus(v) },
        { field: 'sender', placeholder: 'All requesters' },
      ];
      specs.forEach(({ field, placeholder, display }) => {
        const select = document.querySelector(`.fr-log-filter[data-fr="${scenarioId}"][data-field="${field}"]`);
        if (!select) return;
        const current = select.value;
        const values = uniqueSorted(rows.map((r) => r[field]));
        select.innerHTML = `<option value="">${placeholder}</option>` +
          values.map((v) => `<option value="${escapeHtml(v)}" ${v === current ? 'selected' : ''}>${escapeHtml(display ? display(v) : v)}</option>`).join('');
      });
    }

    function getActiveLogFilters(scenarioId) {
      const filters = {};
      document.querySelectorAll(`.fr-log-filter[data-fr="${scenarioId}"]`).forEach((select) => {
        if (select.value) filters[select.dataset.field] = select.value;
      });
      const searchInput = document.querySelector(`.fr-log-search[data-fr="${scenarioId}"]`);
      const search = searchInput ? searchInput.value.trim().toLowerCase() : '';
      return { filters, search };
    }

    function applyLogFilters(scenarioId, rows) {
      const { filters, search } = getActiveLogFilters(scenarioId);
      return rows.filter((r) => {
        for (const [field, value] of Object.entries(filters)) {
          if (String(r[field]) !== value) return false;
        }
        if (search) {
          const haystack = r.cells.map(([, value]) => htmlToPlainText(value)).join(' ').toLowerCase();
          if (!haystack.includes(search)) return false;
        }
        return true;
      });
    }

    function renderLogTableRows(scenarioId, rows) {
      const tbody = document.querySelector(`#fr-logs-table-${scenarioId} tbody`);
      const totalRows = (scenarioLogRowsCache[scenarioId] || []).length;
      const colspan = (scenarioLogRowsCache[scenarioId]?.[0]?.cells.length || 10) + 1;
      tbody.innerHTML = rows.length
        ? rows.map((r) => `
            <tr>
              <td class="fr-time-cell">${escapeHtml(new Date(r.timestamp).toLocaleString())}</td>
              ${r.cells.map(([, value]) => `<td>${value}</td>`).join('')}
            </tr>
          `).join('')
        : `<tr><td colspan="${colspan}">${totalRows ? 'No log rows match the current filters.' : 'No messages processed yet &mdash; edit a row above to trigger the agent.'}</td></tr>`;
      const countEl = document.getElementById(`fr-log-filter-count-${scenarioId}`);
      if (countEl) countEl.textContent = totalRows ? `Showing ${rows.length} of ${totalRows} row(s)` : '';
    }

    function refreshFilteredLogView(scenarioId) {
      const allRows = scenarioLogRowsCache[scenarioId] || [];
      renderLogTableRows(scenarioId, applyLogFilters(scenarioId, allRows));
    }

    async function toggleConsolidatedLogs(scenarioId) {
      const wrap = document.getElementById(`fr-logs-wrap-${scenarioId}`);
      const button = document.getElementById(`fr-logs-button-${scenarioId}`);
      const showing = wrap.style.display === 'block';

      if (showing) {
        wrap.style.display = 'none';
        button.textContent = 'View consolidated logs';
        return;
      }

      const tbody = document.querySelector(`#fr-logs-table-${scenarioId} tbody`);
      const insightEl = document.getElementById(`fr-insight-${scenarioId}`);
      tbody.innerHTML = '<tr><td colspan="11">Loading...</td></tr>';
      wrap.style.display = 'block';
      button.textContent = 'Hide consolidated logs';
      insightEl.innerHTML = buildFrequencyInsights(scenarioId);

      try {
        const rows = await fetchScenarioLogRows(scenarioId);
        scenarioLogRowsCache[scenarioId] = rows;
        populateLogFilterOptions(scenarioId, rows);
        refreshFilteredLogView(scenarioId);
      } catch (err) {
        tbody.innerHTML = `<tr><td colspan="11">Failed to load logs: ${escapeHtml(err.message)}</td></tr>`;
      }
    }

    function toCsvValue(value) {
      const str = String(value ?? '');
      return /[",\n]/.test(str) ? '"' + str.replace(/"/g, '""') + '"' : str;
    }

    async function downloadConsolidatedLogsCsv(scenarioId) {
      const button = document.getElementById(`fr-logs-download-${scenarioId}`);
      const originalText = button.textContent;
      button.textContent = 'Preparing...';

      try {
        let allRows = scenarioLogRowsCache[scenarioId];
        if (!allRows) {
          allRows = await fetchScenarioLogRows(scenarioId);
          scenarioLogRowsCache[scenarioId] = allRows;
        }
        const rows = applyLogFilters(scenarioId, allRows);
        const header = ['Date & Time', ...(rows[0] ? rows[0].cells.map(([label]) => label) : frCoverageCells({}).map(([label]) => label))];
        const csvRows = rows.map((r) => [
          new Date(r.timestamp).toLocaleString(),
          ...r.cells.map(([, value]) => htmlToPlainText(value)),
        ]);
        const csv = [header, ...csvRows].map((row) => row.map(toCsvValue).join(',')).join('\r\n');
        const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-');
        const { filters, search } = getActiveLogFilters(scenarioId);
        const isFiltered = Object.keys(filters).length > 0 || !!search;
        const link = document.createElement('a');
        link.href = url;
        link.download = `${scenarioId}-consolidated-logs${isFiltered ? '-filtered' : ''}-${stamp}.csv`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(url);
      } catch (err) {
        button.textContent = 'Export failed';
        setTimeout(() => { button.textContent = originalText; }, 2000);
        return;
      }
      button.textContent = originalText;
    }

    async function postTriage(message, approvedStepIds) {
      const response = await fetch('/triage', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, approved_step_ids: approvedStepIds || [] })
      });
      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`HTTP ${response.status}: ${errorText}`);
      }
      return await response.json();
    }

    async function pingServer() {
      const badge = document.getElementById('agent-badge');
      const badgeText = document.getElementById('agent-badge-text');
      try {
        const response = await fetch('/');
        if (!response.ok) throw new Error('not ok');
        badge.className = 'agent-badge running';
        badgeText.textContent = 'Agent Running';
      } catch (err) {
        badge.className = 'agent-badge stopped';
        badgeText.textContent = 'Agent Stopped';
      }
    }

    async function refreshStatusPanel() {
      try {
        const response = await fetch('/memory');
        const memory = await response.json();
        document.getElementById('stat-received').textContent = memory.total_received;
        document.getElementById('stat-processed').textContent = memory.total_processed;
        document.getElementById('stat-pending').textContent = memory.total_pending;
        document.getElementById('stat-open').textContent = memory.jira_tickets_open;
        document.getElementById('stat-closed').textContent = memory.jira_tickets_closed;
        const contextEl = document.getElementById('reusable-context-note');
        if (contextEl) {
          const entries = Object.entries(memory.reusable_context || {});
          contextEl.textContent = entries.length
            ? 'Reusable context (FR-06 Memory): ' + entries.map(([k, v]) => `${k.replace(/_/g, ' ')} = "${v}"`).join(' · ')
            : 'Reusable context (FR-06 Memory): none stored yet.';
        }
      } catch (err) {
        document.getElementById('stat-received').textContent = 'Unavailable';
      }
    }

    async function runTests() {
      document.getElementById('test-output').textContent = 'Running tests... this may take a few seconds.';
      try {
        const response = await fetch('/run-tests', { method: 'POST' });
        if (!response.ok) {
          const errorText = await response.text();
          throw new Error(`HTTP ${response.status}: ${errorText}`);
        }
        const result = await response.json();
        document.getElementById('test-output').textContent = `${result.success ? 'PASS' : 'FAIL'} (code ${result.return_code})\n\n${result.stdout || ''}${result.stderr || ''}`;
        await runScenario('FR-01');
        await runHiddenScenarioCoverage();
        document.getElementById('test-output').textContent += '\n\n(FR-01 through FR-10 scenario messages re-executed live; consolidated logs and Agent Analyser below now reflect fresh mock data.)';
      } catch (err) {
        document.getElementById('test-output').textContent = `Error: ${err.message}`;
      }
    }

    async function resetDemoData() {
      const btn = document.getElementById('reset-demo-button');
      btn.disabled = true;
      btn.textContent = 'Resetting...';
      document.getElementById('test-output').textContent = 'Resetting server memory (duplicate history, tickets, articles)...';
      try {
        await fetch('/reset', { method: 'POST' });
        Object.keys(scenarioRequestMeta).forEach((key) => delete scenarioRequestMeta[key]);
        Object.keys(scenarioLogRowsCache).forEach((key) => delete scenarioLogRowsCache[key]);

        await runScenario('FR-01');
        await runHiddenScenarioCoverage();

        const wrap = document.getElementById('fr-logs-wrap-FR-01');
        if (wrap && wrap.style.display === 'block') {
          const rows = await fetchScenarioLogRows('FR-01');
          scenarioLogRowsCache['FR-01'] = rows;
          populateLogFilterOptions('FR-01', rows);
          refreshFilteredLogView('FR-01');
        }

        document.getElementById('test-output').textContent =
          'Demo data reset. Server-side memory (duplicate fingerprints, Jira tickets, SharePoint articles) is cleared, and every scenario message was reprocessed as brand new — free to test again without hitting duplicate suppression.';
      } catch (err) {
        document.getElementById('test-output').textContent = `Error resetting demo data: ${err.message}`;
      } finally {
        btn.disabled = false;
        btn.textContent = 'Reset demo data';
      }
    }

    function addressOptions(selectedEmail) {
      const known = addressBook.some((p) => p.email === selectedEmail);
      const extra = known ? '' : `<option value="${escapeHtml(selectedEmail)}" selected>${escapeHtml(selectedEmail)}</option>`;
      return extra + addressBook.map((p) => `<option value="${p.email}" ${p.email === selectedEmail ? 'selected' : ''}>${p.name} &lt;${p.email}&gt;</option>`).join('');
    }

    function roleOptions(selectedRole) {
      const roles = [
        { value: 'employee', label: 'Employee' },
        { value: 'ops_manager', label: 'Ops Manager' },
        { value: 'knowledge_manager', label: 'Knowledge Manager' },
      ];
      return roles.map((r) => `<option value="${r.value}" ${r.value === selectedRole ? 'selected' : ''}>${r.label}</option>`).join('');
    }

    const CHANNEL_LABELS = { email: 'Email', simulated: 'Simulated message channel', teams: 'Teams' };
    const TOOL_LABELS = { jira: 'Jira', sharepoint: 'SharePoint', teams: 'Teams' };
    const CHANNEL_SAMPLES = {
      email: [
        { subject: 'Login broken for mobile app', body: 'Users are reporting the mobile app login is broken, please raise a ticket to investigate.' },
        { subject: 'Update deployment runbook', body: 'Please publish an updated deployment runbook article to the knowledge base.' },
        { subject: 'Not sure about next steps', body: 'Not sure who owns this request, could you clarify?' },
        { subject: 'Thanks for the update', body: 'Thanks for resolving that so quickly, everything looks good now.' },
        { subject: 'Remove duplicate ticket', body: 'Please delete the duplicate ticket from last week, it is no longer needed.' },
      ],
      simulated: [
        { subject: 'Publish updated incident runbook', body: 'Please publish the updated incident response runbook article to the knowledge base.' },
        { subject: 'Homepage failing to load', body: 'The homepage is failing to load for many users, please raise a ticket for this outage.' },
        { subject: 'Notify external partner', body: 'Please notify partner.contact@gmail.com directly that the payment service is back online.' },
        { subject: 'Uncertain about this task', body: 'Not sure who owns this particular request, could you help clarify?' },
        { subject: 'FYI meeting notes', body: 'Sharing the meeting notes from yesterday for your records.' },
      ],
      teams: [
        { subject: 'Payment service restored', body: 'Please let the team know that the payment service is back online now.' },
        { subject: 'Printer offline in office', body: 'The office printer has been offline all morning, please log a ticket for this outage.' },
        { subject: 'Publish security policy update', body: 'Please publish the updated security policy document to the knowledge base.' },
        { subject: 'Unclear next steps for client', body: 'Unclear what the client actually needs here, could you clarify?' },
        { subject: 'Great job everyone', body: 'Great job on the release yesterday, no further action needed.' },
      ],
    };
    const channelSampleIndex = { email: 0, simulated: 0, teams: 0 };

    function nextChannelSample(channel) {
      const samples = CHANNEL_SAMPLES[channel];
      if (!samples || !samples.length) return null;
      const count = channelSampleIndex[channel] || 0;
      channelSampleIndex[channel] = count + 1;
      const base = samples[count % samples.length];
      if (count < samples.length) return { subject: base.subject, body: base.body };
      return { subject: base.subject, body: `${base.body} (retest #${count + 1})` };
    }

    function channelOptions(selectedChannel) {
      const channels = [
        { value: 'email', label: CHANNEL_LABELS.email },
        { value: 'simulated', label: CHANNEL_LABELS.simulated },
        { value: 'teams', label: CHANNEL_LABELS.teams },
      ];
      return channels.map((c) => `<option value="${c.value}" ${c.value === selectedChannel ? 'selected' : ''}>${c.label}</option>`).join('');
    }

    function messageFieldsHtml(prefix, message) {
      return `
        <div class="fr-input-grid fr-input-grid-3">
          <div>
            <label class="fr-field-label">Sender (address book)</label>
            <select id="fr-sender-${prefix}" class="fr-field">${addressOptions(message.sender)}</select>
          </div>
          <div>
            <label class="fr-field-label">Role</label>
            <select id="fr-role-${prefix}" class="fr-field">${roleOptions(message.role || 'employee')}</select>
          </div>
          <div>
            <label class="fr-field-label">Channel</label>
            <select id="fr-channel-${prefix}" class="fr-field">${channelOptions(message.channel || 'simulated')}</select>
          </div>
        </div>
        <label class="fr-field-label">Subject</label>
        <input id="fr-subject-${prefix}" class="fr-field" type="text" value="${escapeHtml(message.subject || '')}" />
        <label class="fr-field-label">Body</label>
        <textarea id="fr-body-${prefix}" class="fr-field fr-body">${escapeHtml(message.body || '')}</textarea>
      `;
    }

    function messageFieldSlots(scenarioId, index, message) {
      const prefix = `${scenarioId}-${index}`;
      return {
        time: `<div id="fr-time-${prefix}" class="fr-time-cell">Not sent yet</div>`,
        channel: `<select id="fr-channel-${prefix}" class="fr-field-sm fr-auto-field fr-channel-field" data-prefix="${prefix}" data-scenario="${scenarioId}">${channelOptions(message.channel || 'simulated')}</select>`,
        requester: `<select id="fr-sender-${prefix}" class="fr-field-sm fr-auto-field fr-sender-field" data-prefix="${prefix}">${addressOptions(message.sender)}</select>` +
          `<input type="hidden" id="fr-role-${prefix}" value="${escapeHtml(message.role || 'employee')}" />`,
        description: `<input type="hidden" id="fr-subject-${prefix}" value="${escapeHtml(message.subject || '')}" />` +
          `<textarea id="fr-body-${prefix}" class="fr-field-sm fr-body-sm fr-auto-field" placeholder="Message body">${escapeHtml(message.body || '')}</textarea>`,
        analyser: `<div id="fr-analysis-${prefix}" class="fr-analysis-cell">Waiting for the agent...</div>`,
        status: `<span class="pill pending pill-sm" id="fr-row-pill-${prefix}">pending</span>` +
          `<div class="fr-status-reason" id="fr-status-reason-${prefix}"></div>`,
        intent: `<div id="fr-intent-${prefix}" class="fr-intent-cell">&mdash;</div>`,
      };
    }

    function messageTableSingleRowHtml(scenario) {
      const scenarioId = scenario.id;
      const slotsByIndex = scenario.messages.map((message, index) => messageFieldSlots(scenarioId, index, message));
      const keys = scenario.showIntent
        ? ['description', 'intent', 'requester', 'status']
        : ['description', 'requester', 'status'];
      const tdClassByKey = { requester: 'fr-sender-cell', description: 'fr-message-cell', intent: 'fr-intent-cell' };
      const slotTd = (key) => `<td class="fr-slot-td${tdClassByKey[key] ? ' ' + tdClassByKey[key] : ''}">` +
        slotsByIndex.map((slots, index) => `<div class="fr-slot" data-scenario="${scenarioId}" data-index="${index}"${index === 0 ? '' : ' style="display:none;"'}>${slots[key]}</div>`).join('') +
        `</td>`;
      const hiddenKeys = scenario.showIntent ? [] : ['intent'];
      const hiddenSlots = hiddenKeys.map((key) =>
        slotsByIndex.map((slots) => slots[key]).join('')
      ).join('');
      const pickerOptions = scenario.messages.map((message, index) =>
        `<option value="${index}" id="fr-picker-opt-${scenarioId}-${index}" data-subject="${escapeHtml(message.subject || `Message ${index + 1}`)}" data-channel="${escapeHtml(message.channel || 'simulated')}">Message ${index + 1} (pending)</option>`
      ).join('');
      const columnCount = 3 + keys.length;
      const analyserSlots = slotsByIndex.map((slots, index) =>
        `<div class="fr-slot" data-scenario="${scenarioId}" data-index="${index}"${index === 0 ? '' : ' style="display:none;"'}>${slots.analyser}</div>`
      ).join('');

      return `
        <tr>
          ${slotTd('time')}
          ${slotTd('channel')}
          <td><select class="fr-field-sm fr-msg-picker" data-scenario="${scenarioId}">${pickerOptions}</select></td>
          ${keys.map(slotTd).join('')}
          ${hiddenKeys.length ? `<td style="display:none;">${hiddenSlots}</td>` : ''}
        </tr>
        <tr class="fr-analyser-row">
          <td colspan="${columnCount}" class="fr-analysis-cell">
            <div class="fr-io-label">Agent Analyser</div>
            ${analyserSlots}
          </td>
        </tr>
      `;
    }

    function messageTableHtml(scenario) {
      return `
        ${scenario.autonomous ? '<div class="fr-config-note">Connecting a real message channel (email/Teams) requires configuration &mdash; contact your admin team.</div>' : ''}
        <div class="fr-table-wrap">
          <table class="fr-message-table">
            <thead>
              <tr>
                <th>Timeline</th><th>Channel Type</th><th>Message ID</th>
                <th>Intent Message</th>${scenario.showIntent ? '<th>Intent Classification</th>' : ''}<th>Requester</th>
                <th>Current Status</th>
              </tr>
            </thead>
            <tbody>
              ${messageTableSingleRowHtml(scenario)}
            </tbody>
          </table>
        </div>

        <button class="ghost fr-logs-button" data-fr="${scenario.id}" id="fr-logs-button-${scenario.id}" style="width:auto; padding:8px 14px;">View consolidated logs</button>
        <button class="ghost fr-logs-download" data-fr="${scenario.id}" id="fr-logs-download-${scenario.id}" style="width:auto; padding:8px 14px; margin-left:8px;">Download CSV</button>
        <div id="fr-logs-wrap-${scenario.id}" style="display:none; margin-top:8px;">
          <div class="fr-insight-panel" id="fr-insight-${scenario.id}"></div>
          <div class="fr-log-filters">
            <select class="fr-field-sm fr-log-filter" data-fr="${scenario.id}" data-field="channel"><option value="">All channels</option></select>
            <select class="fr-field-sm fr-log-filter" data-fr="${scenario.id}" data-field="intent"><option value="">All intents</option></select>
            <select class="fr-field-sm fr-log-filter" data-fr="${scenario.id}" data-field="status"><option value="">All statuses</option></select>
            <select class="fr-field-sm fr-log-filter" data-fr="${scenario.id}" data-field="sender"><option value="">All requesters</option></select>
            <input type="text" class="fr-field-sm fr-log-search" data-fr="${scenario.id}" placeholder="Search across all coverage fields..." />
            <button class="ghost fr-log-filter-clear" data-fr="${scenario.id}" style="width:auto; padding:6px 12px;">Clear filters</button>
            <span class="fr-log-filter-count" id="fr-log-filter-count-${scenario.id}"></span>
          </div>
          <div class="fr-table-wrap">
            <table class="fr-message-table fr-log-table" id="fr-logs-table-${scenario.id}">
              <thead>
                <tr>
                  <th>Date &amp; Time</th><th>Message Ingestion</th><th>Intent Classification</th>
                  <th>Planner</th><th>Tool execution</th><th>Human approval</th><th>Memory</th>
                  <th>Observability</th><th>Error handling</th><th>Response generation</th>
                  <th>Responsible AI control</th>
                </tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
      `;
    }

    function inputSectionHtml(scenario) {
      if (scenario.messages) {
        return messageTableHtml(scenario);
      }
      return messageFieldsHtml(scenario.id, scenario.message);
    }

    function readMessageFields(prefix) {
      return {
        sender: document.getElementById(`fr-sender-${prefix}`).value,
        role: document.getElementById(`fr-role-${prefix}`).value,
        channel: document.getElementById(`fr-channel-${prefix}`).value,
        subject: document.getElementById(`fr-subject-${prefix}`).value,
        body: document.getElementById(`fr-body-${prefix}`).value,
      };
    }

    function buildFrGrid() {
      const grid = document.getElementById('fr-grid');
      grid.innerHTML = frScenarios.filter((scenario) => !scenario.hidden).map((scenario) => `
        <div class="fr-card" id="fr-card-${scenario.id}">
          ${scenario.messages ? '' : `<span class="pill pending" id="fr-pill-${scenario.id}">pending</span>`}

          ${inputSectionHtml(scenario)}

          ${scenario.messages
            ? (scenario.autonomous ? '' : `<button class="ghost" data-fr="${scenario.id}" style="margin-top:10px;">Run scenario</button>`)
            : `<button class="ghost" data-fr="${scenario.id}">Run scenario</button>
               <div class="fr-io-label" style="margin-top:12px;">Output</div>
               <div id="fr-out-${scenario.id}" class="fr-result">Not run yet.</div>`}
        </div>
      `).join('');

      grid.querySelectorAll('button[data-fr]:not(.fr-logs-button):not(.fr-logs-download):not(.fr-log-filter-clear)').forEach((btn) => {
        btn.addEventListener('click', () => runScenario(btn.dataset.fr));
      });

      grid.querySelectorAll('.fr-logs-button').forEach((btn) => {
        btn.addEventListener('click', () => toggleConsolidatedLogs(btn.dataset.fr));
      });

      grid.querySelectorAll('.fr-logs-download').forEach((btn) => {
        btn.addEventListener('click', () => downloadConsolidatedLogsCsv(btn.dataset.fr));
      });

      grid.querySelectorAll('.fr-log-filter').forEach((select) => {
        select.addEventListener('change', () => refreshFilteredLogView(select.dataset.fr));
      });

      grid.querySelectorAll('.fr-log-search').forEach((input) => {
        input.addEventListener('input', debounce(() => refreshFilteredLogView(input.dataset.fr), 250));
      });

      grid.querySelectorAll('.fr-log-filter-clear').forEach((btn) => {
        btn.addEventListener('click', () => {
          const scenarioId = btn.dataset.fr;
          grid.querySelectorAll(`.fr-log-filter[data-fr="${scenarioId}"]`).forEach((select) => { select.value = ''; });
          const searchInput = grid.querySelector(`.fr-log-search[data-fr="${scenarioId}"]`);
          if (searchInput) searchInput.value = '';
          refreshFilteredLogView(scenarioId);
        });
      });

      grid.querySelectorAll('.fr-sender-field').forEach((select) => {
        select.addEventListener('change', () => {
          const prefix = select.dataset.prefix;
          const entry = addressBook.find((p) => p.email === select.value);
          const roleField = document.getElementById(`fr-role-${prefix}`);
          if (roleField) roleField.value = entry ? entry.role : 'employee';
          if (entry && entry.sample) {
            const subjectField = document.getElementById(`fr-subject-${prefix}`);
            const bodyField = document.getElementById(`fr-body-${prefix}`);
            if (subjectField) subjectField.value = entry.sample.subject;
            if (bodyField) bodyField.value = entry.sample.body;
          }
        });
      });

      grid.querySelectorAll('.fr-channel-field').forEach((select) => {
        select.addEventListener('change', () => {
          const scenario = frScenarios.find((s) => s.id === select.dataset.scenario);
          if (!scenario || !scenario.channelDrivesContent) return;
          const prefix = select.dataset.prefix;
          const sample = nextChannelSample(select.value);
          if (sample) {
            const subjectField = document.getElementById(`fr-subject-${prefix}`);
            const bodyField = document.getElementById(`fr-body-${prefix}`);
            if (subjectField) subjectField.value = sample.subject;
            if (bodyField) bodyField.value = sample.body;
          }
          const pickerOption = document.getElementById(`fr-picker-opt-${prefix}`);
          if (pickerOption) {
            pickerOption.dataset.channel = select.value;
            if (sample) pickerOption.dataset.subject = sample.subject;
          }
          filterMsgPickerByChannel(select.dataset.scenario);
        });
      });

      grid.querySelectorAll('.fr-message-table .fr-auto-field').forEach((field) => {
        const handler = debounce(() => {
          const slot = field.closest('.fr-slot');
          if (!slot) return;
          runScenarioRow(slot.dataset.scenario, parseInt(slot.dataset.index, 10));
        }, 900);
        field.addEventListener('change', handler);
        field.addEventListener('input', handler);
      });

      grid.querySelectorAll('.fr-msg-picker').forEach((picker) => {
        picker.addEventListener('change', () => {
          showSlot(picker.dataset.scenario, picker.value);
          filterMsgPickerByChannel(picker.dataset.scenario);
        });
        filterMsgPickerByChannel(picker.dataset.scenario);
      });

      grid.addEventListener('click', (e) => {
        const btn = e.target.closest('.fr-approve-btn');
        if (!btn) return;
        approveStep(btn.dataset.scenario, parseInt(btn.dataset.index, 10), btn.dataset.step);
      });
    }

    function statusLabel(status) {
      const map = {
        completed: 'Completed',
        waiting_approval: 'Hold — Waiting Human Approval',
        needs_clarification: 'Pending',
        duplicate_suppressed: 'Duplicate — already processed',
        failed: 'Rejected',
        partial_failure: 'Partially completed',
      };
      return map[status] || status;
    }

    function humanizeStatus(status) {
      const map = {
        completed: 'Completed',
        waiting_approval: 'Hold — Waiting Human Approval',
        needs_clarification: 'Pending',
        duplicate_suppressed: 'Duplicate',
        failed: 'Rejected',
        partial_failure: 'Partial',
      };
      return map[status] || String(status || '').replace(/_/g, ' ');
    }

    function humanizeIntent(intent) {
      const labels = {
        ticket_creation: 'Ticket creation',
        knowledge_update: 'Knowledge base update',
        notification: 'Notification',
        clarification: 'Clarification needed',
        no_action: 'No action needed',
      };
      return labels[intent] || intent || 'Unclassified';
    }

    function describeToolAction(r) {
      const ticketId = (r.output || {}).ticket_id;
      const articleId = (r.output || {}).article_id;
      if (r.tool_name === 'sharepoint' && r.action === 'semantic_search') return 'searched the knowledge base (semantic search)';
      if (r.tool_name === 'sharepoint' && r.action === 'upsert_article') return `updated the SharePoint knowledge base${articleId ? ` (${articleId})` : ''}`;
      if (r.tool_name === 'jira' && r.action === 'create_or_update_ticket') return `created a Jira ticket${ticketId ? ` (${ticketId})` : ''}`;
      if (r.tool_name === 'jira' && r.action === 'close_or_delete_ticket') return `closed a Jira ticket${ticketId ? ` (${ticketId})` : ''}`;
      if (r.tool_name === 'teams' && r.action === 'send_notification') return 'sent a Teams/email notification';
      return `${r.tool_name}.${r.action}`;
    }

    function describePlanStep(step) {
      const p = step.params || {};
      if (step.tool_name === 'sharepoint' && step.action === 'semantic_search') {
        return `Search the knowledge base for related articles (query: "${escapeHtml(p.query || '')}")`;
      }
      if (step.tool_name === 'sharepoint' && step.action === 'upsert_article') {
        return `Publish knowledge base article "${escapeHtml(p.title || '')}" (id: ${escapeHtml(p.article_id || '')})`;
      }
      if (step.tool_name === 'jira' && step.action === 'create_or_update_ticket') {
        return `Create a Jira ticket "${escapeHtml(p.subject || '')}" (reported by ${escapeHtml(p.reporter || '')})`;
      }
      if (step.tool_name === 'jira' && step.action === 'close_or_delete_ticket') {
        return `Close/delete the Jira ticket for "${escapeHtml(p.subject || '')}"`;
      }
      if (step.tool_name === 'teams' && step.action === 'send_notification') {
        return `Send a Teams/email notification to ${escapeHtml(p.channel || '')}`;
      }
      return `${escapeHtml(step.tool_name)}.${escapeHtml(step.action)}`;
    }

    function humanizeOutcome(result) {
      const actionCount = (result.results || []).length;
      switch (result.status) {
        case 'completed': {
          if (!actionCount) return 'Reviewed — no action was needed for this message.';
          const actions = result.results.filter((r) => r.status === 'success').map(describeToolAction);
          return actions.length ? `Done — ${actions.join(', then ')}.` : 'Done — all steps completed.';
        }
        case 'waiting_approval':
          return `Paused for review — ${(result.waiting_approval[0] || {}).reason || "this step needs a manager's approval"}.`;
        case 'needs_clarification':
          return 'The request was too vague to act on — the agent asked the sender to clarify.';
        case 'duplicate_suppressed':
          return 'Recognized as a repeat of an earlier message — skipped to avoid duplicate work.';
        case 'failed':
          return `Could not be completed — ${(result.errors || [])[0] || 'an error occurred'}.`;
        case 'partial_failure':
          return `Partly completed — ${(result.errors || [])[0] || 'one step failed'}.`;
        default:
          return result.summary || '';
      }
    }

    function humanizeToolResult(r) {
      const out = r.output || {};
      if (r.tool_name === 'jira' && r.action === 'create_or_update_ticket') {
        return r.status === 'success'
          ? `Created Jira ticket <strong>${escapeHtml(out.ticket_id)}</strong> &mdash; "${escapeHtml(out.subject || '')}" (priority: ${escapeHtml(out.priority)})`
          : `Could not create Jira ticket &mdash; ${escapeHtml(r.error || '')}`;
      }
      if (r.tool_name === 'jira' && r.action === 'close_or_delete_ticket') {
        return r.status === 'success'
          ? `Closed/removed Jira ticket <strong>${escapeHtml(out.ticket_id || '(no match found)')}</strong>`
          : `Could not close ticket &mdash; ${escapeHtml(r.error || '')}`;
      }
      if (r.tool_name === 'sharepoint' && r.action === 'semantic_search') {
        if (r.status !== 'success') return `Knowledge base search failed &mdash; ${escapeHtml(r.error || '')}`;
        const results = out.results || [];
        return results.length
          ? `Searched knowledge base &mdash; found ${results.length} related article(s): ${results.map((a) => escapeHtml(a.title)).join(', ')}`
          : 'Searched knowledge base &mdash; no related articles found';
      }
      if (r.tool_name === 'sharepoint' && r.action === 'upsert_article') {
        return r.status === 'success'
          ? `Knowledge base article "${escapeHtml(out.article_id)}" ${escapeHtml(out.status)}`
          : `Could not publish knowledge base article &mdash; ${escapeHtml(r.error || '')}`;
      }
      if (r.tool_name === 'teams' && r.action === 'send_notification') {
        return r.status === 'success'
          ? `Notification sent to <strong>${escapeHtml(out.channel)}</strong>`
          : `Could not send notification &mdash; ${escapeHtml(r.error || '')}`;
      }
      return `${escapeHtml(r.tool_name)}.${escapeHtml(r.action)}: ${escapeHtml(r.status)}`;
    }

    function planExecutionTableHtml(result, rowCtx) {
      const plan = result.plan || [];
      if (!plan.length) {
        return result.intent
          ? '<details class="fr-raw"><summary>Plan &amp; execution</summary><div class="result-summary">No tool steps were planned for this message.</div></details>'
          : '';
      }
      const resultsByStep = {};
      (result.results || []).forEach((r) => { resultsByStep[r.step_id] = r; });
      const waitingIds = new Set((result.waiting_approval || []).map((s) => s.step_id));

      const rows = plan.map((step, index) => {
        const execResult = resultsByStep[step.step_id];
        let outcomeCell;
        if (waitingIds.has(step.step_id)) {
          const approveBtn = rowCtx
            ? `<button type="button" class="ghost fr-approve-btn" data-scenario="${escapeHtml(rowCtx.scenarioId)}" data-index="${rowCtx.index}" data-step="${escapeHtml(step.step_id)}" style="margin-top:4px; padding:3px 8px; font-size:11px;">Approve</button>`
            : '';
          outcomeCell = `<span class="pill waiting_approval pill-sm">Hold</span>${approveBtn}`;
        } else if (execResult) {
          const ok = execResult.status === 'success';
          outcomeCell = `<span class="pill ${ok ? 'completed' : 'failed'} pill-sm">${ok ? 'Success' : 'Failed'}</span>` +
            `<div class="fr-plan-outcome-detail">${humanizeToolResult(execResult)}</div>`;
        } else {
          outcomeCell = '<span class="pill pending pill-sm">Not run</span>';
        }
        const approvalCell = step.requires_approval
          ? `Yes <span class="fr-approval-tag">(Human approval)</span>${step.reason ? `<div class="fr-plan-outcome-detail">${escapeHtml(step.reason)}</div>` : ''}`
          : 'No <span class="fr-approval-tag">(Auto approved)</span>';
        return `
          <tr>
            <td>${index + 1}</td>
            <td class="fr-plan-tool-cell">${escapeHtml(TOOL_LABELS[step.tool_name] || step.tool_name)}</td>
            <td class="fr-plan-step-desc">${describePlanStep(step)}</td>
            <td>${approvalCell}</td>
            <td>${outcomeCell}</td>
          </tr>
        `;
      }).join('');

      return `
        <details class="fr-raw">
          <summary>Plan &amp; execution</summary>
          <div class="fr-table-wrap">
            <table class="fr-message-table fr-plan-table">
              <thead>
                <tr class="fr-plan-group-row">
                  <th colspan="4" class="fr-plan-group-th">Plan (before action execution)</th>
                  <th colspan="1" class="fr-exec-group-th">Execution (Tool execution)</th>
                </tr>
                <tr><th>Step</th><th>Tool</th><th>Planned action</th><th>Approval needed</th><th>Outcome</th></tr>
              </thead>
              <tbody>${rows}</tbody>
            </table>
          </div>
        </details>
      `;
    }

    function traceTableHtml(result) {
      const trace = result.trace || [];
      if (!trace.length) return '';
      const rows = trace.map((e, i) => `
        <tr>
          <td>${i + 1}</td>
          <td class="fr-plan-tool-cell">${escapeHtml(e.event.replace(/_/g, ' '))}</td>
          <td class="fr-time-cell">${escapeHtml(new Date(e.timestamp).toLocaleString())}</td>
        </tr>
      `).join('');
      return `
        <details class="fr-raw">
          <summary>Decision trail (${trace.length} events)</summary>
          <div class="fr-table-wrap">
            <table class="fr-message-table fr-detail-table">
              <thead><tr><th>#</th><th>Decision point</th><th>Timestamp</th></tr></thead>
              <tbody>${rows}</tbody>
            </table>
          </div>
        </details>
      `;
    }

    function acknowledgmentTableHtml(result, opts) {
      if (!result.acknowledgment) return '';
      const ack = result.acknowledgment;
      const rows = ack.status === 'success'
        ? [
            ['Auto-reply sent to', escapeHtml((ack.output || {}).channel || 'n/a')],
            ['Message', escapeHtml((ack.output || {}).message || '')],
          ]
        : [
            ['Auto-reply', '<span class="pill failed pill-sm">Failed</span>'],
            ['Error', escapeHtml(ack.error || '')],
          ];
      if (opts && opts.includeRequestId && result.request_id) {
        rows.unshift(['Request ID', escapeHtml(result.request_id)]);
      }
      return `
        <details class="fr-raw">
          <summary>&#8617; Auto-reply</summary>
          <div class="fr-table-wrap">
            <table class="fr-message-table fr-detail-table">
              <tbody>
                ${rows.map(([label, value]) => `<tr><td class="fr-detail-label">${label}</td><td class="fr-detail-value">${value}</td></tr>`).join('')}
              </tbody>
            </table>
          </div>
        </details>
      `;
    }

    function requestDetailsTableHtml(result) {
      const rows = [];
      if (result.channel) rows.push(['Channel', escapeHtml(CHANNEL_LABELS[result.channel] || result.channel)]);
      if (result.message_id) rows.push(['Message ID', escapeHtml(result.message_id.toUpperCase())]);
      if (result.request_id) rows.push(['Request ID', escapeHtml(result.request_id)]);
      rows.push(['Status', `<span class="pill ${result.status} pill-sm">${escapeHtml(statusLabel(result.status))}</span>`]);
      rows.push(['Summary', escapeHtml(result.summary)]);
      if (result.errors && result.errors.length) {
        rows.push(['Problems found', '<ul class="result-list result-list-error">' +
          result.errors.map((e) => `<li>${escapeHtml(e)}</li>`).join('') + '</ul>']);
      }

      return `
        <div class="fr-table-wrap">
          <table class="fr-message-table fr-detail-table">
            <tbody>
              ${rows.map(([label, value]) => `<tr><td class="fr-detail-label">${label}</td><td class="fr-detail-value">${value}</td></tr>`).join('')}
            </tbody>
          </table>
        </div>
      `;
    }

    function responsibleAiSummary(result) {
      const plan = result.plan || [];
      const contractNote = 'action-contract enforced (no unsupported tool call possible)';
      if (!plan.length) return `n/a &mdash; no tool steps to screen &middot; ${contractNote}`;
      const reasons = plan.filter((s) => s.reason).map((s) => s.reason);
      if (!reasons.length) return `Checks passed &mdash; no flags &middot; ${contractNote}`;
      const categories = new Set();
      reasons.forEach((r) => {
        if (/not authorized/.test(r)) categories.add('Authorization');
        if (/external/.test(r)) categories.add('External recipient');
        if (/destructive/.test(r)) categories.add('Destructive action');
        if (/sensitive content/.test(r)) categories.add('Sensitive content');
      });
      return `${Array.from(categories).map(escapeHtml).join(', ')} flagged &middot; ${contractNote}`;
    }

    function frCoverageCells(result) {
      const plan = result.plan || [];
      const toolNames = Array.from(new Set((result.results || []).map((r) => TOOL_LABELS[r.tool_name] || r.tool_name)));

      return [
        ['Message Ingestion', `${escapeHtml(CHANNEL_LABELS[result.channel] || result.channel || 'n/a')} &middot; ${escapeHtml(result.message_id ? result.message_id.toUpperCase() : 'n/a')}`],
        ['Intent Classification', escapeHtml(result.intent ? humanizeIntent(result.intent) : 'n/a')],
        ['Planner', plan.length ? `${plan.length} step(s) planned` : (result.intent ? 'No steps planned' : 'n/a')],
        ['Tool execution', toolNames.length ? escapeHtml(toolNames.join(', ')) : 'No tools called'],
        ['Human approval', (result.waiting_approval || []).length
          ? `${result.waiting_approval.length} step(s) awaiting approval`
          : (plan.some((s) => s.requires_approval) ? 'Human approved' : (plan.length ? 'Auto approved' : 'Not required'))],
        ['Memory', result.status === 'duplicate_suppressed' ? 'Duplicate detected' : 'New request'],
        ['Observability', `${(result.trace || []).length} event(s) logged`],
        ['Error handling', (result.errors || []).length ? `${result.errors.length} error(s)` : 'No errors'],
        ['Response generation', result.acknowledgment
          ? (result.acknowledgment.status === 'success' ? 'Summary + auto-reply sent' : 'Summary generated, reply failed')
          : 'Summary generated'],
        ['Responsible AI control', responsibleAiSummary(result)],
      ];
    }

    function frCoverageTableHtml(result) {
      const cells = frCoverageCells(result);
      return `
        <div class="result-block-title">Requirement coverage for this message</div>
        <div class="fr-table-wrap">
          <table class="fr-message-table fr-coverage-table">
            <thead><tr>${cells.map(([label]) => `<th>${escapeHtml(label)}</th>`).join('')}</tr></thead>
            <tbody><tr>${cells.map(([, value]) => `<td>${value}</td>`).join('')}</tr></tbody>
          </table>
        </div>
      `;
    }

    function renderResult(result) {
      const parts = [];
      parts.push(frCoverageTableHtml(result));
      parts.push(requestDetailsTableHtml(result));
      parts.push(acknowledgmentTableHtml(result));
      parts.push(planExecutionTableHtml(result));
      return parts.join('');
    }

    function setPill(elementId, status, label) {
      const pill = document.getElementById(elementId);
      if (!pill) return;
      pill.className = `pill ${status}`;
      pill.textContent = label || humanizeStatus(status);
    }

    function humanizeStatusForResult(result) {
      const plan = result.plan || [];
      if (result.status === 'completed' && plan.length > 0) {
        const hadApprovalGate = plan.some((s) => s.requires_approval);
        return hadApprovalGate ? 'Human approved' : 'Auto approved';
      }
      return humanizeStatus(result.status);
    }

    function statusReasonForResult(result) {
      if (result.status === 'needs_clarification' || result.status === 'duplicate_suppressed') {
        return result.summary || '';
      }
      if (result.status === 'failed') {
        return (result.errors || [])[0] || result.summary || '';
      }
      return '';
    }

    function showSlot(scenarioId, index) {
      const grid = document.getElementById('fr-grid');
      const picker = grid.querySelector(`.fr-msg-picker[data-scenario="${scenarioId}"]`);
      if (picker) picker.value = String(index);
      grid.querySelectorAll(`.fr-slot[data-scenario="${scenarioId}"]`).forEach((slot) => {
        slot.style.display = slot.dataset.index === String(index) ? '' : 'none';
      });
    }

    function filterMsgPickerByChannel(scenarioId) {
      const grid = document.getElementById('fr-grid');
      const picker = grid.querySelector(`.fr-msg-picker[data-scenario="${scenarioId}"]`);
      if (!picker) return;
      const options = Array.from(picker.options);
      const activeOption = options.find((o) => o.value === picker.value);
      const activeChannel = activeOption ? activeOption.dataset.channel : null;
      options.forEach((opt) => {
        opt.hidden = Boolean(activeChannel) && opt.dataset.channel !== activeChannel;
      });
    }

    function applyResultToRow(scenarioId, index, message, result) {
      const prefix = `${scenarioId}-${index}`;
      const pillEl = document.getElementById(`fr-row-pill-${prefix}`);
      const analysisEl = document.getElementById(`fr-analysis-${prefix}`);
      const timeEl = document.getElementById(`fr-time-${prefix}`);
      const intentEl = document.getElementById(`fr-intent-${prefix}`);
      trackRequestMeta(scenarioId, message, result);
      const statusLabelText = humanizeStatusForResult(result);
      pillEl.className = `pill ${result.status} pill-sm`;
      pillEl.textContent = statusLabelText;
      const reasonEl = document.getElementById(`fr-status-reason-${prefix}`);
      if (reasonEl) reasonEl.textContent = statusReasonForResult(result);
      if (result.received_at) {
        timeEl.textContent = new Date(result.received_at).toLocaleString();
      }
      {
        const pickerOption = document.getElementById(`fr-picker-opt-${prefix}`);
        if (pickerOption) {
          const subjectField = document.getElementById(`fr-subject-${prefix}`);
          const currentSubject = (subjectField && subjectField.value) || pickerOption.dataset.subject || '(no subject)';
          const idLabel = result.message_id ? result.message_id.toUpperCase() : 'REJECTED';
          pickerOption.textContent = `${idLabel} — ${currentSubject}`;
        }
      }
      intentEl.textContent = humanizeIntent(result.intent);
      analysisEl.innerHTML =
        `<div class="ai-outcome-line">${escapeHtml(humanizeOutcome(result))}</div>` +
        frCoverageTableHtml(result) +
        acknowledgmentTableHtml(result, { includeRequestId: true }) +
        planExecutionTableHtml(result, { scenarioId, index }) +
        traceTableHtml(result);
      setPill(`fr-pill-${scenarioId}`, result.status, statusLabelText);
      refreshStatusPanel();
    }

    async function approveStep(scenarioId, index, stepId) {
      const prefix = `${scenarioId}-${index}`;
      const analysisEl = document.getElementById(`fr-analysis-${prefix}`);
      const message = readMessageFields(prefix);
      try {
        const result = await postTriage(message, [stepId]);
        applyResultToRow(scenarioId, index, message, result);
      } catch (err) {
        analysisEl.innerHTML += `<div class="result-error">Approve failed: ${escapeHtml(err.message)}</div>`;
      }
    }

    async function runScenarioRow(scenarioId, index, switchView = true) {
      if (switchView) showSlot(scenarioId, index);
      const prefix = `${scenarioId}-${index}`;
      const pillEl = document.getElementById(`fr-row-pill-${prefix}`);
      const analysisEl = document.getElementById(`fr-analysis-${prefix}`);
      const intentEl = document.getElementById(`fr-intent-${prefix}`);
      pillEl.className = 'pill pending pill-sm';
      pillEl.textContent = 'pending';
      analysisEl.innerHTML = '<span class="result-pending">Analyzing...</span>';
      intentEl.textContent = '…';

      const message = readMessageFields(prefix);

      try {
        const result = await postTriage(message);
        applyResultToRow(scenarioId, index, message, result);
        return result;
      } catch (err) {
        pillEl.className = 'pill failed pill-sm';
        pillEl.textContent = 'failed';
        intentEl.textContent = '—';
        analysisEl.innerHTML = `<span class="result-error">Error: ${escapeHtml(err.message)}</span>`;
        setPill(`fr-pill-${scenarioId}`, 'failed');
        refreshStatusPanel();
        return null;
      }
    }

    async function runScenario(id) {
      const scenario = frScenarios.find((s) => s.id === id);

      if (scenario.messages) {
        const grid = document.getElementById('fr-grid');
        const picker = grid.querySelector(`.fr-msg-picker[data-scenario="${id}"]`);
        const previousIndex = picker ? parseInt(picker.value, 10) || 0 : 0;
        let lastResult = null;
        for (let i = 0; i < scenario.messages.length; i++) {
          lastResult = await runScenarioRow(id, i, false);
        }
        showSlot(id, previousIndex);
        filterMsgPickerByChannel(id);
        return { scenario, result: lastResult };
      }

      const outEl = document.getElementById(`fr-out-${id}`);
      setPill(`fr-pill-${id}`, 'pending');
      outEl.innerHTML = '<span class="result-pending">Running...</span>';

      try {
        const message = readMessageFields(id);
        let result = await postTriage(message);
        if (scenario.repeat) {
          result = await postTriage(message);
        }
        setPill(`fr-pill-${id}`, result.status);

        let html = renderResult(result);

        if (scenario.showTrace) {
          const logsResp = await fetch(`/logs?request_id=${result.request_id}`);
          const logs = await logsResp.json();
          html += `<div class="result-block-title">Audit trace (${logs.total} events)</div><ul class="result-list">` +
            logs.events.map((e) => `<li><strong>${escapeHtml(e.event)}</strong> &mdash; ${escapeHtml(e.timestamp)}</li>`).join('') + '</ul>';
        }

        html += `<details class="fr-raw"><summary>Show technical details (raw JSON)</summary><pre>${escapeHtml(JSON.stringify(result, null, 2))}</pre></details>`;

        outEl.innerHTML = html;
        refreshStatusPanel();
        return { scenario, result };
      } catch (err) {
        setPill(`fr-pill-${id}`, 'failed');
        outEl.innerHTML = `<span class="result-error">Error: ${escapeHtml(err.message)}</span>`;
        refreshStatusPanel();
        return { scenario, result: null, error: err.message };
      }
    }

    async function runHiddenScenarioCoverage() {
      const rest = frScenarios.filter((s) => s.id !== 'FR-01');
      for (const scenario of rest) {
        const messages = scenario.messages || (scenario.message ? [scenario.message] : []);
        for (const message of messages) {
          const result = await postTriage(message);
          trackRequestMeta('FR-01', message, result);
          if (scenario.repeat) {
            const dup = await postTriage(message);
            trackRequestMeta('FR-01', message, dup);
          }
        }
      }
      refreshStatusPanel();
    }

    document.addEventListener('DOMContentLoaded', () => {
      buildFrGrid();
      pingServer();
      refreshStatusPanel();
      document.getElementById('run-tests-button').addEventListener('click', runTests);
      document.getElementById('reset-demo-button').addEventListener('click', resetDemoData);
      document.getElementById('summary-report-button').addEventListener('click', generateSummaryReport);

      // Autonomous agent: cards flagged `autonomous` (the inbox, FR-01) are processed
      // automatically on load, exactly as a live triage agent would poll and act on
      // new mail without a human pressing a button. Other FR cards stay manual since
      // they exist to let a reviewer deliberately probe one requirement at a time.
      frScenarios.filter((s) => s.autonomous && !s.hidden).forEach((s) => {
        setTimeout(() => runScenario(s.id), 900);
      });
    });
  </script>
</body>
</html>
'''

DASHBOARD_HTML = DASHBOARD_HTML.replace("__LNT_LOGO_URI__", LNT_LOGO_DATA_URI).replace(
    "__LTM_LOGO_SVG__", LTM_LOGO_SVG
)

app = FastAPI(title="AI Assistant API")


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Safety net for genuinely unexpected bugs (not TriageError/ValidationError,
    which are already handled inside the assistant). Logs the real exception
    server-side but never leaks internals to the client - the assistant's own
    business-logic failures already return a structured ProcessResult, so
    anything reaching this handler is an actual defect worth investigating.
    """
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"error": "An unexpected internal error occurred. Please try again."},
    )


assistant = BusinessMessageAssistant()


class TriageRequest(BaseModel):
    message: dict
    approved_step_ids: list[str] = Field(default_factory=list)


@app.get("/")
def root():
    return {"status": "AI Assistant is running"}


@app.get("/logs")
def get_logs(request_id: str | None = None):
    events = assistant.audit.for_request(request_id) if request_id else assistant.audit.events
    return {"total": len(events), "events": [e.model_dump() for e in events]}


@app.get("/results")
def get_all_results():
    return {"total": len(assistant.all_results), "results": [r.model_dump() for r in assistant.all_results]}


@app.get("/memory")
def get_memory():
    jira_tool = assistant.registry.get_tool("jira")
    tickets = jira_tool._tickets.values() if jira_tool else []
    open_tickets = sum(1 for t in tickets if t["status"] != "closed")
    closed_tickets = sum(1 for t in tickets if t["status"] == "closed")
    return {
        "request_count": len(assistant.memory.request_history),
        "recent_requests": list(assistant.memory.request_history)[-10:],
        "reusable_context": assistant.memory.reusable_context,
        "total_received": assistant.total_received,
        "total_processed": assistant.total_processed,
        "total_pending": assistant.total_pending,
        "jira_tickets_open": open_tickets,
        "jira_tickets_closed": closed_tickets,
    }


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    return DASHBOARD_HTML


@app.post("/triage", response_model=ProcessResult)
def triage(request: TriageRequest):
    return assistant.process_message(request.message, approved_step_ids=request.approved_step_ids)


@app.post("/run-tests")
def run_tests():
    process = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=ROOT_DIR,
        capture_output=True,
        text=True,
    )
    return {
        "success": process.returncode == 0,
        "return_code": process.returncode,
        "stdout": process.stdout,
        "stderr": process.stderr,
    }


@app.post("/reset")
def reset_demo_state():
    global assistant
    assistant = BusinessMessageAssistant()
    return {"status": "reset"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8080, log_level="info")

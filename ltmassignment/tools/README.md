# tools/

Personal extensions for demonstrating real-world integration ideas. **Not part of the graded assignment** — the assignment itself is intentionally local-only with mocked tools and no real credentials (see the main README's assumptions). Nothing here is imported by `src/`, and nothing here runs in `pytest`.

## email_bridge.py

Polls a real mailbox you own over IMAP and forwards new mail to the running FastAPI app's `/triage` endpoint, so a genuine email can trigger the assistant end-to-end.

**Free/open-source only, per the assignment's constraints — nothing here requires a paid tier:**
- IMAP polling was chosen specifically over a push webhook because polling needs only a free personal Gmail/Outlook account and Python's standard library (`imaplib`, `email`) — no external service.
- Deliberately **not** using SendGrid/Mailgun/Postmark inbound-parse webhooks or Microsoft Graph API subscriptions here: those either need a paid plan past free-tier volume, a purchased domain, or (for Graph) admin consent on a real Azure AD tenant. They're mentioned in the README's "Extension Guidance" purely as *what production would look like*, not as something to actually set up for this assignment.
- No new pip dependency was added — `imaplib`/`email`/`urllib`/`json` are all in the Python standard library, so `requirements.txt` is untouched.

### 1. Enable IMAP and create an app password

Never use your real account password here. Generate a dedicated app password instead:

- **Gmail**: Google Account → Security → 2-Step Verification (must be on) → App passwords → generate one for "Mail". Also confirm IMAP is enabled under Gmail settings → "Forwarding and POP/IMAP".
- **Outlook/Microsoft 365**: Account → Security → Advanced security options → App passwords → generate one. (Some tenants disable IMAP/app passwords by admin policy — if LTM's corporate mailbox blocks this, use a personal Gmail/Outlook account instead for the demo.)

### 2. Set credentials as environment variables (never commit these, never paste them into chat)

PowerShell:
```powershell
$env:BRIDGE_IMAP_USER = "you@example.com"
$env:BRIDGE_IMAP_APP_PASSWORD = "your-16-char-app-password"
# Only needed if not using Gmail:
# $env:BRIDGE_IMAP_HOST = "outlook.office365.com"
```

### 3. Run it (with the FastAPI server already running on port 8080)

```powershell
./.venv/Scripts/python.exe tools/email_bridge.py
```

It polls every 15 seconds (`BRIDGE_POLL_SECONDS` to change), forwards each unread message as `{"sender": <From address>, "channel": "email", "subject": ..., "body": ...}`, prints the resulting `request_id`/`intent`/`status`, and marks the message read so it isn't reprocessed. Watch `/logs`, `/memory`, or the dashboard's status panel update in real time as your real emails get triaged.

### Limitations (by design, kept simple on purpose)

- No retry/backoff beyond the fixed poll interval.
- Attachments and HTML-only emails (no plain-text part) are ignored.
- `role` defaults to `employee` for every sender (there's no real directory lookup) — override with `BRIDGE_DEFAULT_ROLE` if you want to test approval-gated roles.
- This is a pull/polling model, not a push webhook — fine for a personal demo, not how you'd wire up a real production mailbox (see the README's "Extension Guidance" for the webhook/Graph API alternative).

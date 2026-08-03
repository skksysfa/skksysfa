"""Personal IMAP -> /triage bridge.

NOT part of the graded assignment. The assignment is scoped to run fully
local with mocked tools and no real credentials; this script is a separate,
optional extension for demonstrating what a real email integration would
look like, using a mailbox you personally own.

What it does: polls your inbox for unread mail, forwards each message to
the running FastAPI triage API (POST /triage) as a "channel": "email"
message, then marks it read so it isn't re-processed.

Credentials are read ONLY from environment variables - never hardcode a
password here, never commit one, and never paste one into a chat/AI tool.
Use an app password (not your real account password); see the setup notes
in tools/README.md for how to generate one on Gmail/Outlook.

Usage (PowerShell):
    $env:BRIDGE_IMAP_USER = "you@example.com"
    $env:BRIDGE_IMAP_APP_PASSWORD = "your-app-password"
    ./.venv/Scripts/python.exe tools/email_bridge.py

Stop with Ctrl+C.
"""
from __future__ import annotations

import email
import imaplib
import json
import os
import time
import urllib.request
from email.header import decode_header
from email.utils import parseaddr

IMAP_HOST = os.environ.get("BRIDGE_IMAP_HOST", "imap.gmail.com")
IMAP_PORT = int(os.environ.get("BRIDGE_IMAP_PORT", "993"))
IMAP_USER = os.environ["BRIDGE_IMAP_USER"]
IMAP_APP_PASSWORD = os.environ["BRIDGE_IMAP_APP_PASSWORD"]
TRIAGE_URL = os.environ.get("BRIDGE_TRIAGE_URL", "http://127.0.0.1:8080/triage")
POLL_SECONDS = int(os.environ.get("BRIDGE_POLL_SECONDS", "15"))
DEFAULT_ROLE = os.environ.get("BRIDGE_DEFAULT_ROLE", "employee")


def _decode_mime_words(value: str) -> str:
    decoded = []
    for text, encoding in decode_header(value or ""):
        if isinstance(text, bytes):
            decoded.append(text.decode(encoding or "utf-8", errors="replace"))
        else:
            decoded.append(text)
    return "".join(decoded)


def _extract_body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and not part.get("Content-Disposition"):
                payload = part.get_payload(decode=True)
                charset = part.get_content_charset() or "utf-8"
                return (payload or b"").decode(charset, errors="replace")
        return ""
    payload = msg.get_payload(decode=True)
    if not payload:
        return ""
    charset = msg.get_content_charset() or "utf-8"
    return payload.decode(charset, errors="replace")


def _post_to_triage(sender: str, subject: str, body: str) -> dict:
    message = {
        "sender": sender,
        "role": DEFAULT_ROLE,
        "channel": "email",
        "subject": subject,
        "body": body,
    }
    payload = json.dumps({"message": message, "approved_step_ids": []}).encode("utf-8")
    request = urllib.request.Request(
        TRIAGE_URL, data=payload, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def _poll_once(imap: imaplib.IMAP4_SSL) -> int:
    imap.select("INBOX")
    status, data = imap.search(None, "UNSEEN")
    if status != "OK":
        return 0

    processed = 0
    for msg_id in data[0].split():
        status, msg_data = imap.fetch(msg_id, "(RFC822)")
        if status != "OK" or not msg_data or not msg_data[0]:
            continue

        msg = email.message_from_bytes(msg_data[0][1])
        subject = _decode_mime_words(msg.get("Subject", ""))
        _, sender_addr = parseaddr(msg.get("From", ""))
        body = _extract_body(msg).strip()

        if not sender_addr or not body:
            print(f"Skipping message {msg_id.decode()}: missing sender or body")
            imap.store(msg_id, "+FLAGS", "\\Seen")
            continue

        try:
            result = _post_to_triage(sender_addr, subject, body)
            print(
                f"[{result.get('request_id')}] {sender_addr} -> "
                f"intent={result.get('intent')} status={result.get('status')}"
            )
        except Exception as exc:  # noqa: BLE001 - keep the poll loop alive on any single failure
            print(f"Failed to triage message {msg_id.decode()} from {sender_addr}: {exc}")
            continue

        imap.store(msg_id, "+FLAGS", "\\Seen")
        processed += 1

    return processed


def main() -> None:
    print(f"Connecting to {IMAP_HOST}:{IMAP_PORT} as {IMAP_USER} ...")
    with imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT) as imap:
        imap.login(IMAP_USER, IMAP_APP_PASSWORD)
        print(f"Connected. Polling every {POLL_SECONDS}s. Triage endpoint: {TRIAGE_URL}")
        print("Press Ctrl+C to stop.")
        while True:
            try:
                count = _poll_once(imap)
                if count:
                    print(f"Processed {count} new message(s).")
            except imaplib.IMAP4.abort:
                print("IMAP connection dropped, reconnecting...")
                imap.login(IMAP_USER, IMAP_APP_PASSWORD)
            time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()

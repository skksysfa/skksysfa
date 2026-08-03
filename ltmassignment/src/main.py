from __future__ import annotations

import json

from src.agents import BusinessMessageAssistant

SAMPLE_MESSAGES = [
    {
        "sender": "ops@ltm.com",
        "role": "employee",
        "channel": "email",
        "subject": "Checkout outage",
        "body": "Please create a ticket for checkout API outage affecting all customers.",
    },
    {
        "sender": "kb.manager@ltm.com",
        "role": "knowledge_manager",
        "channel": "teams",
        "subject": "Publish incident response runbook",
        "body": "Please publish the incident response runbook to the knowledge base.",
    },
    {
        "sender": "support.lead@ltm.com",
        "role": "employee",
        "channel": "simulated",
        "subject": "Notify support team",
        "body": "Notify support.team@ltm.com that the payment service is back online.",
    },
]


def main() -> None:
    assistant = BusinessMessageAssistant()
    for index, message in enumerate(SAMPLE_MESSAGES, start=1):
        result = assistant.process_message(message)
        print(f"--- Message {index}: {message['subject']} ---")
        print(json.dumps(result.model_dump(), indent=2, default=str))
        print()


if __name__ == "__main__":
    main()

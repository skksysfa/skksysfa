import pytest

from src.exceptions import UnsupportedToolActionError, ToolExecutionError
from src.tool_registry import ToolRegistry
from src.tools.jira_tool import JiraTool
from src.tools.sharepoint_tool import SharePointTool
from src.tools.teams_tool import TeamsTool


# FR-04: mock tool execution


def test_jira_tool_create_ticket():
    jira = JiraTool()
    ticket = jira.create_or_update_ticket(
        subject="Checkout outage",
        description="Checkout API is down for all customers.",
        reporter="ops@contoso.com",
    )
    assert ticket["ticket_id"].startswith("TCKT-")
    assert ticket["status"] == "open"
    assert ticket["reporter"] == "ops@contoso.com"

    with pytest.raises(ToolExecutionError):
        jira.create_or_update_ticket(subject="", description="x", reporter="a@contoso.com")


def test_sharepoint_semantic_search_returns_ranked_documents():
    sharepoint = SharePointTool()
    result = sharepoint.semantic_search(query="incident response runbook")
    assert result["results"], "expected at least one ranked document"
    assert result["results"][0]["article_id"] == "incident-response-runbook"
    scores = [item["score"] for item in result["results"]]
    assert scores == sorted(scores, reverse=True)


def test_teams_tool_validates_input_fields():
    teams = TeamsTool()
    ok = teams.send_notification(channel="support@contoso.com", message="Service restored")
    assert ok["status"] == "sent"

    with pytest.raises(ToolExecutionError):
        teams.send_notification(channel="", message="Service restored")

    with pytest.raises(ToolExecutionError):
        teams.send_notification(channel="support@contoso.com", message="")


def test_registry_rejects_invalid_tool_call():
    registry = ToolRegistry()
    registry.register(JiraTool())

    with pytest.raises(UnsupportedToolActionError):
        registry.execute("nonexistent_tool", "create_or_update_ticket", {})

    with pytest.raises(UnsupportedToolActionError):
        registry.execute("jira", "delete_everything", {})

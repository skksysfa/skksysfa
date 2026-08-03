from __future__ import annotations

from typing import Any

from src.exceptions import ToolExecutionError, UnsupportedToolActionError
from src.tools.base import BaseTool

_SEED_ARTICLES: dict[str, dict[str, Any]] = {
    "incident-response-runbook": {
        "title": "Incident Response Runbook",
        "tags": ["incident", "runbook", "response", "outage"],
        "body": "Steps to triage and resolve production incidents.",
    },
    "checkout-outage-playbook": {
        "title": "Checkout Outage Playbook",
        "tags": ["checkout", "outage", "playbook", "api"],
        "body": "Playbook for checkout API outages.",
    },
    "onboarding-guide": {
        "title": "Onboarding Guide",
        "tags": ["onboarding", "guide", "employee"],
        "body": "Guide for onboarding new employees.",
    },
}


class SharePointTool(BaseTool):
    """Mock SharePoint-like adapter: semantic_search and upsert_article."""

    name = "sharepoint"

    def __init__(self) -> None:
        self._articles: dict[str, dict[str, Any]] = {
            article_id: dict(article) for article_id, article in _SEED_ARTICLES.items()
        }

    def supported_actions(self) -> set[str]:
        return {"semantic_search", "upsert_article"}

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        if action == "semantic_search":
            return self.semantic_search(**params)
        if action == "upsert_article":
            return self.upsert_article(**params)
        raise UnsupportedToolActionError(f"SharePointTool does not support action '{action}'")

    def semantic_search(self, query: str, top_k: int = 3) -> dict[str, Any]:
        if not query or not str(query).strip():
            raise ToolExecutionError("query is required for semantic search")

        query_terms = {term.lower() for term in query.split() if len(term) >= 3}
        scored: list[tuple[int, str, dict[str, Any]]] = []
        for article_id, article in self._articles.items():
            tag_set = {tag.lower() for tag in article.get("tags", [])}
            title_terms = {term.lower() for term in article.get("title", "").split()}
            score = len(query_terms & tag_set) + len(query_terms & title_terms)
            if score > 0:
                scored.append((score, article_id, article))

        scored.sort(key=lambda item: item[0], reverse=True)
        results = [
            {"article_id": article_id, "score": score, **article}
            for score, article_id, article in scored[:top_k]
        ]
        return {"results": results, "query": query}

    def upsert_article(
        self,
        article_id: str,
        title: str,
        body: str = "",
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        if not article_id:
            raise ToolExecutionError("article_id is required to upsert an article")
        if not title or not str(title).strip():
            raise ToolExecutionError("title is required to upsert an article")

        is_update = article_id in self._articles
        self._articles[article_id] = {
            "title": title,
            "body": body,
            "tags": tags or [],
        }
        return {
            "article_id": article_id,
            "status": "updated" if is_update else "created",
        }

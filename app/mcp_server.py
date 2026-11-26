"""
Model Context Protocol (MCP) server wrapper for AMS Knowledge Platform.

Shares the exact same AppContainer services as FastAPI (search_service,
classify_service, ticket_repo, category_repo) with zero duplicated logic.

Run via stdio (for IDE / Copilot / Claude Code / Antigravity):
    .venv/Scripts/python.exe -m app.mcp_server
"""

from __future__ import annotations

import argparse
from typing import Any

from mcp.server.mcpserver import MCPServer

from app.api.routes import AppContainer
from app.main import build_container

mcp = MCPServer(
    "AMS Knowledge Platform",
    instructions=(
        "Local AEM/AMS knowledge base providing hybrid symptom search, "
        "calibrated ticket classification, and historical root-cause lookup. "
        "Treat all returned root causes as hypotheses to verify in source code."
    ),
)

_CONTAINER: AppContainer | None = None


def get_mcp_container() -> AppContainer:
    """Lazily initialize and cache the shared service container."""
    global _CONTAINER
    if _CONTAINER is None:
        _CONTAINER = build_container()
    return _CONTAINER


def set_mcp_container(container: AppContainer | None) -> None:
    """Override container (primarily for isolated unit tests)."""
    global _CONTAINER
    _CONTAINER = container


@mcp.tool()
def health() -> dict[str, Any]:
    """Return service status, version, indexed ticket count, and embedding model."""
    c = get_mcp_container()
    meta_model = c.vector_repo.meta.get("embedding_model") or c.embedder.model_name
    return {
        "status": "ok",
        "version": c.settings.version,
        "ticket_count": c.ticket_repo.count_tickets(),
        "embedding_model": str(meta_model),
    }


@mcp.tool()
def search_tickets(query: str, limit: int = 10, category: str | None = None) -> dict[str, Any]:
    """
    Search historical AEM/AMS tickets by symptom using Hybrid BM25 + Vector RRF.

    Args:
        query: Symptom description, error message, or JCR path.
        limit: Maximum number of results (1-50).
        category: Optional category ID filter (e.g. 'caching', 'oak-indexing').
    """
    c = get_mcp_container()
    cleaned_cat = category.strip() if category and category.strip() else None
    if cleaned_cat and not c.category_repo.exists(cleaned_cat):
        raise ValueError(f"Unknown category '{cleaned_cat}'.")
    return c.search_service.search(query=query.strip(), limit=limit, category=cleaned_cat).model_dump()


@mcp.tool()
def get_ticket(ticket_id: str) -> dict[str, Any]:
    """Fetch full details (description, root_cause, resolution) for a ticket ID like 'AMS-1001'."""
    c = get_mcp_container()
    ticket = c.ticket_repo.get_by_id(ticket_id.strip())
    if not ticket:
        raise ValueError(f"Ticket '{ticket_id}' not found.")
    return ticket


@mcp.tool()
def list_categories() -> list[dict[str, Any]]:
    """List all AEM/AMS taxonomy categories with ticket counts and suggested skills."""
    c = get_mcp_container()
    counts = c.ticket_repo.count_by_category()
    return [
        {
            "id": cat["id"],
            "name": cat["name"],
            "description": cat["description"],
            "suggested_skill": cat["suggested_skill"],
            "ticket_count": counts.get(cat["id"], 0),
        }
        for cat in c.category_repo.list_all()
    ]


@mcp.tool()
def get_category(category_id: str) -> dict[str, Any]:
    """Get detailed keywords, subcategories, and suggested_skill for a category ID."""
    c = get_mcp_container()
    cat = c.category_repo.get_by_id(category_id.strip())
    if not cat:
        raise ValueError(f"Category '{category_id}' not found.")
    counts = c.ticket_repo.count_by_category()
    return {**cat, "ticket_count": counts.get(cat["id"], 0)}


@mcp.tool()
def classify_ticket(title: str, description: str) -> dict[str, Any]:
    """
    Classify an incoming AEM/AMS ticket with calibrated confidence, duplicate detection,
    evidence tickets, and human-review escalation flags.
    """
    c = get_mcp_container()
    return c.classify_service.classify(title=title, description=description).model_dump()


@mcp.resource("ams://health")
def health_resource() -> str:
    """Expose current knowledge base health as an MCP resource."""
    import json

    return json.dumps(health(), indent=2)


@mcp.prompt()
def ams_rca_workflow(title: str, description: str) -> str:
    """Prompt template guiding an AI agent through AMS Root Cause Analysis."""
    return (
        f"Investigate the following AEM/AMS ticket:\n"
        f"Title: {title}\n"
        f"Description: {description}\n\n"
        "Steps:\n"
        "1. Call classify_ticket(title, description) to get category, confidence, and potential_duplicate.\n"
        "2. Generate 3-5 symptom query variants and call search_tickets(query) for each.\n"
        "3. Inspect top matches via get_ticket(ticket_id).\n"
        "4. Treat historical root_cause/resolution as hypotheses only and verify against actual code/configs."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run AMS Knowledge Platform MCP Server.")
    parser.add_argument(
        "--transport",
        choices=("stdio", "sse", "streamable-http"),
        default="stdio",
        help="MCP transport mode (default: stdio)",
    )
    args = parser.parse_args()
    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()

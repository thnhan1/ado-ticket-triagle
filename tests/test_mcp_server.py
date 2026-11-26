"""Unit tests for the FastMCP server wrapper."""

from __future__ import annotations

import pytest

from app.main import build_container
from app.mcp_server import (
    classify_ticket,
    get_category,
    get_ticket,
    health,
    list_categories,
    search_tickets,
    set_mcp_container,
)


def test_mcp_tools_use_shared_services(sample_kb_settings) -> None:
    settings, embedder = sample_kb_settings
    container = build_container(settings=settings, embedder=embedder)
    set_mcp_container(container)
    try:
        h = health()
        assert h["status"] == "ok"
        assert h["ticket_count"] == 48

        cats = list_categories()
        assert len(cats) == 6

        cat = get_category("caching")
        assert cat["suggested_skill"] == "cache-investigation"

        srch = search_tickets("traversed 100000 nodes", limit=3)
        assert srch["count"] > 0

        tkt = get_ticket("AMS-1001")
        assert tkt["category"] == "caching"

        cls = classify_ticket(
            title="Dispatcher flush agent returns HTTP 403 Forbidden",
            description="ReplicationAction FLUSH failed with status 403 against dispatcher01 invalidate.cache",
        )
        assert cls["category"] == "caching"
        assert "evidence" in cls

        with pytest.raises(ValueError):
            get_ticket("AMS-DOES-NOT-EXIST")
    finally:
        set_mcp_container(None)

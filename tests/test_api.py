"""Integration tests for FastAPI REST endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app


def test_all_rest_endpoints(sample_kb_settings) -> None:
    settings, embedder = sample_kb_settings
    app = create_app(settings=settings, embedder=embedder)

    with TestClient(app) as client:
        # 1. Health
        r_health = client.get("/api/v1/health")
        assert r_health.status_code == 200
        health_data = r_health.json()
        assert health_data["status"] == "ok"
        assert health_data["ticket_count"] == 48

        # 2. Categories list & detail
        r_cats = client.get("/api/v1/categories")
        assert r_cats.status_code == 200
        cats = r_cats.json()
        assert len(cats) == 6
        assert sum(c["ticket_count"] for c in cats) == 48

        r_cat = client.get("/api/v1/categories/oak-indexing")
        assert r_cat.status_code == 200
        assert r_cat.json()["suggested_skill"] == "query-index-analysis"

        assert client.get("/api/v1/categories/unknown-cat").status_code == 404

        # 3. Ticket detail
        r_ticket = client.get("/api/v1/tickets/AMS-1017")
        assert r_ticket.status_code == 200
        ticket_data = r_ticket.json()
        assert ticket_data["category"] == "oak-indexing"
        assert ticket_data["workaround"]
        assert ticket_data["completed_solution"] == ticket_data["resolution"]
        assert ticket_data["ticket_url"].startswith("https://")
        assert len(ticket_data["ticket_links"]) >= 1
        assert len(ticket_data["related_tickets"]) >= 1
        assert client.get("/api/v1/tickets/AMS-9999").status_code == 404

        # 4. Hybrid search
        r_search = client.get("/api/v1/search", params={"q": "traversed 100000 nodes", "limit": 5})
        assert r_search.status_code == 200
        search_payload = r_search.json()
        assert search_payload["count"] > 0
        assert any(it["ticket_id"] == "AMS-1017" for it in search_payload["results"])

        # Whitespace query -> 422
        assert client.get("/api/v1/search", params={"q": "   "}).status_code == 422
        # Unknown category filter -> 404
        assert client.get("/api/v1/search", params={"q": "cache", "category": "bad"}).status_code == 404

        # 5. Classify
        r_cls = client.post(
            "/api/v1/classify",
            json={
                "title": "CorruptIndexException Unexpected EOF in cqPageLucene",
                "description": "Lucene index crashed after sudden EC2 reboot with EOFException.",
            },
        )
        assert r_cls.status_code == 200
        cls_data = r_cls.json()
        assert cls_data["category"] == "oak-indexing"
        assert len(cls_data["evidence"]) > 0
        assert cls_data["evidence"][0]["ticket_url"].startswith("https://")

        # Invalid empty classify request -> 422
        assert client.post("/api/v1/classify", json={"title": "  ", "description": "abc"}).status_code == 422

        # 6. OpenAPI docs
        assert client.get("/docs").status_code == 200

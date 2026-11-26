"""Unit tests for RRF math, AEM synonym expansion, and FTS5 special-character sanitization."""

from __future__ import annotations

import pytest

from app.repositories.ticket_repo import TicketRepository
from app.repositories.vector_repo import VectorRepository
from app.services.search_service import SearchService, reciprocal_rank_fusion


def test_reciprocal_rank_fusion_exact_formula() -> None:
    bm25_list = ["AMS-1", "AMS-2", "AMS-3"]
    vec_list = ["AMS-2", "AMS-4", "AMS-1"]

    merged = reciprocal_rank_fusion([bm25_list, vec_list], k=60)
    scores = dict(merged)

    # AMS-2 is rank 2 in bm25 (1/62) + rank 1 in vec (1/61)
    expected_ams2 = (1.0 / 62.0) + (1.0 / 61.0)
    # AMS-1 is rank 1 in bm25 (1/61) + rank 3 in vec (1/63)
    expected_ams1 = (1.0 / 61.0) + (1.0 / 63.0)

    assert merged[0][0] == "AMS-2"
    assert scores["AMS-2"] == pytest.approx(expected_ams2)
    assert scores["AMS-1"] == pytest.approx(expected_ams1)


def test_synonym_expansion_and_special_char_safety(sample_kb_settings) -> None:
    settings, embedder = sample_kb_settings
    t_repo = TicketRepository(settings.db_path, synonym_groups=settings.synonym_groups)
    v_repo = VectorRepository(settings.embeddings_path, settings.ids_path, settings.meta_path)
    svc = SearchService(ticket_repo=t_repo, vector_repo=v_repo, embedder=embedder, settings=settings)

    # Query containing JCR paths, colons, hyphens, wildcards, quotes, and boolean keywords
    tricky_query = '/content/brand/us/en: "403" AND NOT (invalidate.cache*) -- [cq:Page]'
    resp = svc.search(query=tricky_query, limit=5)
    assert resp.count > 0

    # 'statfile' / 'purge' should expand via AEM synonym group to match flush/invalidate tickets
    bm25_hits = t_repo.search_bm25("purge", top_k=10)
    hit_ids = {tid for tid, _ in bm25_hits}
    assert "AMS-1002" in hit_ids or "AMS-1003" in hit_ids


def test_category_filter_restricts_results(sample_kb_settings) -> None:
    settings, embedder = sample_kb_settings
    t_repo = TicketRepository(settings.db_path, synonym_groups=settings.synonym_groups)
    v_repo = VectorRepository(settings.embeddings_path, settings.ids_path, settings.meta_path)
    svc = SearchService(ticket_repo=t_repo, vector_repo=v_repo, embedder=embedder, settings=settings)

    resp = svc.search(query="403 forbidden publish", limit=10, category="auth-permissions")
    assert resp.count > 0
    assert all(item.category == "auth-permissions" for item in resp.results)

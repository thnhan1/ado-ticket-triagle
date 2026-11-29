"""Unit tests for ticket classification, anti-forced-classification gating, and duplicate detection."""

from __future__ import annotations

from app.repositories.category_repo import CategoryRepository
from app.repositories.ticket_repo import TicketRepository
from app.repositories.vector_repo import VectorRepository
from app.services.classify_service import ClassifyService
from app.services.search_service import SearchService


def _make_classify_service(sample_kb_settings) -> ClassifyService:
    settings, embedder = sample_kb_settings
    t_repo = TicketRepository(settings.db_path, synonym_groups=settings.synonym_groups)
    v_repo = VectorRepository(settings.embeddings_path, settings.ids_path, settings.meta_path)
    c_repo = CategoryRepository(settings.categories_path)
    s_svc = SearchService(ticket_repo=t_repo, vector_repo=v_repo, embedder=embedder, settings=settings)
    return ClassifyService(search_service=s_svc, category_repo=c_repo, settings=settings)


def test_high_confidence_classification_and_duplicate_detection(sample_kb_settings) -> None:
    cls_svc = _make_classify_service(sample_kb_settings)
    res = cls_svc.classify(
        title="Updated promotional banner not visible on public website after activation",
        description=(
            "Marketing authors published changes to /content/brand/us/en/home and verified the new banner "
            "appears directly on Publish port 4503, but anonymous visitors hitting the public domain "
            "continue seeing yesterday's HTML page."
        ),
    )
    assert res.category == "caching"
    assert res.suggested_skill == "cache-investigation"
    assert res.potential_duplicate is True
    assert res.duplicate_ticket_id == "AMS-1001"
    assert res.confidence >= 0.60
    assert res.requires_human_review is False


def test_anti_forced_classification_flags_unrelated_ticket(sample_kb_settings) -> None:
    cls_svc = _make_classify_service(sample_kb_settings)
    res = cls_svc.classify(
        title="Cafeteria vending machine swallowed coins",
        description="Breakroom snack machine row B4 jammed when buying pretzels on Tuesday afternoon.",
    )
    assert res.requires_human_review is True
    assert res.confidence < 0.60
    assert "low_confidence" in res.review_reasons or "weak_domain_signal" in res.review_reasons


def test_ambiguous_cross_category_ticket_triggers_human_review(sample_kb_settings) -> None:
    cls_svc = _make_classify_service(sample_kb_settings)
    res = cls_svc.classify(
        title="Dispatcher flush and SAML SSO login both failing after certificate change",
        description=(
            "Dispatcher invalidate returns 403 stale cache while SAML IdP assertion signature "
            "and replication SSLHandshakeException fail simultaneously."
        ),
    )
    assert res.requires_human_review is True
    assert len(res.alternatives) >= 1


def test_multi_label_cross_category_ticket_populates_predicted_categories(sample_kb_settings) -> None:
    cls_svc = _make_classify_service(sample_kb_settings)
    res = cls_svc.classify(
        title="Dispatcher flush and SAML SSO login both failing after certificate change",
        description=(
            "Dispatcher invalidate returns 403 stale cache while SAML IdP assertion signature "
            "and Okta redirect loop fail simultaneously."
        ),
    )
    assert res.is_multi_label is True
    assert len(res.predicted_categories) >= 2
    assert res.category == res.predicted_categories[0]


def test_class_imbalance_does_not_overwhelm_minority_category(tmp_path, project_root) -> None:
    from app.config import Settings
    from ingestion.ingest import ingest_records
    from tests.conftest import DeterministicTestEmbedder

    # 12 majority 'caching' tickets vs only 2 minority 'oak-indexing' tickets
    skewed_tickets = [
        {
            "ticket_id": f"AMS-MAJ-{i}",
            "type": "bug",
            "title": f"Dispatcher cache stale HTML issue variant {i}",
            "description": f"Publish updated but public site serves old cached HTML page {i}.",
            "category": "caching",
            "subcategory": "dispatcher-cache",
            "root_cause": "statfileslevel",
            "resolution": "flush",
            "created": "2026-01-01",
        }
        for i in range(12)
    ] + [
        {
            "ticket_id": "AMS-MIN-1",
            "type": "incident",
            "title": "Slow search query traversed 100000 nodes in Oak",
            "description": "Lucene index missing property causing JCR node traversal warning.",
            "category": "oak-indexing",
            "subcategory": "traversal-query",
            "root_cause": "missing oak index",
            "resolution": "add propertyIndex",
            "created": "2026-01-02",
        },
        {
            "ticket_id": "AMS-MIN-2",
            "type": "bug",
            "title": "Oak Lucene async index lag on DAM Omnisearch",
            "description": "Newly uploaded assets missing from search due to stalled async index.",
            "category": "oak-indexing",
            "subcategory": "lucene-index",
            "root_cause": "async lane stalled",
            "resolution": "abort reindex",
            "created": "2026-01-03",
        },
    ]

    embedder = DeterministicTestEmbedder(dim=128)
    data_dir = tmp_path / "skewed_data"
    ingest_records(skewed_tickets, out_dir=data_dir, embedder=embedder)

    cfg = Settings(
        data_dir=data_dir,
        categories_path=project_root / "knowledge" / "categories.yaml",
        weak_signal_cosine_floor=0.15,
        strong_signal_cosine=0.45,
    )
    t_repo = TicketRepository(cfg.db_path, synonym_groups=cfg.synonym_groups)
    v_repo = VectorRepository(cfg.embeddings_path, cfg.ids_path, cfg.meta_path)
    c_repo = CategoryRepository(cfg.categories_path)
    s_svc = SearchService(ticket_repo=t_repo, vector_repo=v_repo, embedder=embedder, settings=cfg)
    cls_svc = ClassifyService(search_service=s_svc, category_repo=c_repo, settings=cfg)

    res = cls_svc.classify(
        title="Oak query traversed 100000 nodes",
        description="Lucene index missing property causing slow traversal in JCR.",
    )
    assert res.category == "oak-indexing"

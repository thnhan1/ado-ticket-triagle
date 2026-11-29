"""Unit tests for data contract validation and offline ingestion."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.repositories.ticket_repo import TicketRepository
from ingestion.ingest import ingest_knowledge_base
from ingestion.validate import (
    DataValidationError,
    load_and_validate_categories,
    load_and_validate_tickets,
)
from tests.conftest import DeterministicTestEmbedder


def test_sample_knowledge_base_passes_validation(project_root: Path) -> None:
    cats = load_and_validate_categories(project_root / "knowledge" / "categories.yaml")
    assert len(cats) == 6
    tickets = load_and_validate_tickets(project_root / "knowledge" / "tickets.sample.jsonl", cats)
    assert len(tickets) == 48


def test_validation_rejects_missing_required_fields(tmp_path: Path, project_root: Path) -> None:
    cats = load_and_validate_categories(project_root / "knowledge" / "categories.yaml")
    bad_file = tmp_path / "bad.jsonl"
    bad_file.write_text(
        json.dumps(
            {
                "ticket_id": "AMS-9001",
                "title": "Broken page",
                "description": "Page 500 error",
                "category": "caching",
                "root_cause": "",
                "resolution": "Restarted",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(DataValidationError) as exc_info:
        load_and_validate_tickets(bad_file, cats)
    assert "root_cause" in str(exc_info.value)


def test_validation_rejects_unknown_category_and_duplicate_id(tmp_path: Path, project_root: Path) -> None:
    cats = load_and_validate_categories(project_root / "knowledge" / "categories.yaml")
    bad_file = tmp_path / "bad_cat.jsonl"
    rows = [
        {
            "ticket_id": "AMS-9001",
            "title": "Valid row",
            "description": "Desc",
            "category": "caching",
            "root_cause": "RCA",
            "resolution": "Fix",
        },
        {
            "ticket_id": "AMS-9001",
            "title": "Duplicate ID",
            "description": "Desc",
            "category": "caching",
            "root_cause": "RCA",
            "resolution": "Fix",
        },
        {
            "ticket_id": "AMS-9002",
            "title": "Invalid category",
            "description": "Desc",
            "category": "non-existent-category",
            "root_cause": "RCA",
            "resolution": "Fix",
        },
    ]
    bad_file.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    with pytest.raises(DataValidationError) as exc_info:
        load_and_validate_tickets(bad_file, cats)
    msg = str(exc_info.value)
    assert "duplicate ticket_id" in msg
    assert "unknown category" in msg


def test_ingest_indexes_only_symptoms_not_rca_or_resolution(tmp_path: Path, project_root: Path) -> None:
    tickets_file = tmp_path / "tickets.jsonl"
    tickets_file.write_text(
        json.dumps(
            {
                "ticket_id": "AMS-7777",
                "title": "Homepage banner outdated",
                "description": "Visitors still see old hero image",
                "category": "caching",
                "subcategory": "dispatcher-cache",
                "root_cause": "UNIQUE_SECRET_RCA_TOKEN_XYZ987",
                "resolution": "UNIQUE_SECRET_RES_TOKEN_LMN654",
                "ticket_links": ["https://jira.example.internal/browse/AMS-7777"],
                "related_tickets": ["AMS-1001"],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    out_dir = tmp_path / "out"
    meta = ingest_knowledge_base(
        tickets_path=tickets_file,
        categories_path=project_root / "knowledge" / "categories.yaml",
        out_dir=out_dir,
        embedder=DeterministicTestEmbedder(dim=64),
    )
    assert meta["ticket_count"] == 1
    assert (out_dir / "ams_kb.db").exists()
    assert (out_dir / "embeddings.npy").exists()
    assert (out_dir / "ids.json").exists()

    repo = TicketRepository(out_dir / "ams_kb.db")
    stored = repo.get_by_id("AMS-7777")
    assert stored is not None
    assert stored["ticket_links"] == ["https://jira.example.internal/browse/AMS-7777"]
    assert stored["related_tickets"] == ["AMS-1001"]
    # Searching symptom words MUST hit
    assert len(repo.search_bm25("Homepage banner")) == 1
    # Searching tokens present ONLY in root_cause or resolution MUST return 0 hits
    assert repo.search_bm25("UNIQUE_SECRET_RCA_TOKEN_XYZ987") == []
    assert repo.search_bm25("UNIQUE_SECRET_RES_TOKEN_LMN654") == []

"""Offline ingestion pipeline: validates KB data, builds SQLite + FTS5, and saves normalized embeddings."""

from __future__ import annotations

import argparse
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from app.config import Settings, get_settings
from app.services.embedding_service import EmbedderProtocol, FastEmbedService
from ingestion.validate import load_and_validate_categories, load_and_validate_tickets

SCHEMA_SQL = """
DROP TABLE IF EXISTS tickets_fts;
DROP TABLE IF EXISTS tickets;

CREATE TABLE tickets (
    ticket_id TEXT PRIMARY KEY,
    type TEXT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL,
    subcategory TEXT,
    root_cause TEXT NOT NULL,
    workaround TEXT,
    resolution TEXT NOT NULL,
    created TEXT,
    ticket_links_json TEXT NOT NULL DEFAULT '[]',
    related_tickets_json TEXT NOT NULL DEFAULT '[]'
);

CREATE INDEX idx_tickets_category ON tickets(category);

-- Only index symptom fields (title + description), NEVER root_cause or resolution.
CREATE VIRTUAL TABLE tickets_fts USING fts5(
    ticket_id UNINDEXED,
    title,
    description,
    tokenize='porter unicode61'
);
"""


def build_sqlite_index(db_path: Path, tickets: list[dict[str, Any]]) -> None:
    """Create SQLite tickets table and FTS5 symptom index."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    try:
        with conn:
            conn.executescript(SCHEMA_SQL)
            conn.executemany(
                """
                INSERT INTO tickets (
                    ticket_id, type, title, description,
                    category, subcategory, root_cause, workaround, resolution, created,
                    ticket_links_json, related_tickets_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        t["ticket_id"],
                        t["type"],
                        t["title"],
                        t["description"],
                        t["category"],
                        t["subcategory"],
                        t["root_cause"],
                        t.get("workaround"),
                        t["resolution"],
                        t["created"],
                        json.dumps(t.get("ticket_links") or []),
                        json.dumps(t.get("related_tickets") or []),
                    )
                    for t in tickets
                ],
            )
            conn.executemany(
                """
                INSERT INTO tickets_fts (ticket_id, title, description)
                VALUES (?, ?, ?)
                """,
                [(t["ticket_id"], t["title"], t["description"]) for t in tickets],
            )
    finally:
        conn.close()


def ingest_records(
    tickets: list[dict[str, Any]],
    out_dir: Path,
    embedder: EmbedderProtocol,
    version: str = "0.1.0",
) -> dict[str, Any]:
    """Build SQLite + vector artifacts from already-validated ticket dictionaries."""
    t0 = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)

    db_path = out_dir / "ams_kb.db"
    embeddings_path = out_dir / "embeddings.npy"
    ids_path = out_dir / "ids.json"
    meta_path = out_dir / "meta.json"

    build_sqlite_index(db_path, tickets)

    # Strictly embed ONLY symptom fields (title + description)
    symptom_texts = [f"{t['title']}\n{t['description']}" for t in tickets]
    embeddings = embedder.embed_documents(symptom_texts)
    ids = [t["ticket_id"] for t in tickets]

    np.save(str(embeddings_path), embeddings.astype(np.float32))
    ids_path.write_text(json.dumps(ids, indent=2), encoding="utf-8")

    elapsed_s = round(time.perf_counter() - t0, 3)
    meta = {
        "version": version,
        "ticket_count": len(tickets),
        "embedding_model": embedder.model_name,
        "embedding_dim": int(embeddings.shape[1]) if embeddings.ndim == 2 and embeddings.size else 0,
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": elapsed_s,
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def ingest_knowledge_base(
    tickets_path: Path | None = None,
    categories_path: Path | None = None,
    out_dir: Path | None = None,
    embedder: EmbedderProtocol | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Validate YAML + JSONL files and build local SQLite + NumPy vector index."""
    cfg = settings or get_settings()
    resolved_categories = categories_path or cfg.categories_path

    if tickets_path is not None:
        resolved_tickets = tickets_path
    elif cfg.tickets_path.exists():
        resolved_tickets = cfg.tickets_path
    else:
        resolved_tickets = cfg.sample_tickets_path

    resolved_out_dir = out_dir or cfg.data_dir
    categories_by_id = load_and_validate_categories(resolved_categories)
    tickets = load_and_validate_tickets(resolved_tickets, categories_by_id)

    active_embedder = embedder or FastEmbedService(
        model_name=cfg.embedding_model,
        cache_dir=cfg.embedding_cache_dir,
    )
    return ingest_records(
        tickets=tickets,
        out_dir=resolved_out_dir,
        embedder=active_embedder,
        version=cfg.version,
    )


def main() -> None:
    cfg = get_settings()
    parser = argparse.ArgumentParser(description="Ingest AMS tickets into SQLite FTS5 + NumPy embeddings.")
    parser.add_argument("--tickets", type=Path, default=None, help="Path to tickets.jsonl")
    parser.add_argument("--categories", type=Path, default=cfg.categories_path, help="Path to categories.yaml")
    parser.add_argument("--out-dir", type=Path, default=cfg.data_dir, help="Output directory for index files")
    parser.add_argument("--model", type=str, default=cfg.embedding_model, help="FastEmbed model name")
    parser.add_argument("--cache-dir", type=str, default=cfg.embedding_cache_dir, help="Local model cache dir")
    args = parser.parse_args()

    embedder = FastEmbedService(model_name=args.model, cache_dir=args.cache_dir)
    meta = ingest_knowledge_base(
        tickets_path=args.tickets,
        categories_path=args.categories,
        out_dir=args.out_dir,
        embedder=embedder,
        settings=cfg,
    )
    print(
        f"[OK] Ingested {meta['ticket_count']} tickets "
        f"(model={meta['embedding_model']}, dim={meta['embedding_dim']}) "
        f"into '{args.out_dir}' in {meta['elapsed_seconds']}s."
    )


if __name__ == "__main__":
    main()

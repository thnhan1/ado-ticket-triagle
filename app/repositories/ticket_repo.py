"""SQLite + FTS5 repository for ticket storage and BM25 lexical retrieval."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
import json
from pathlib import Path
from typing import Any, Sequence

STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "being",
        "by",
        "for",
        "from",
        "had",
        "has",
        "have",
        "in",
        "into",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "over",
        "such",
        "that",
        "the",
        "their",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "under",
        "up",
        "was",
        "were",
        "when",
        "where",
        "which",
        "while",
        "with",
    }
)


def build_synonym_lookup(synonym_groups: Sequence[Sequence[str]]) -> dict[str, tuple[str, ...]]:
    """Map each term in a synonym group to all terms in that group."""
    lookup: dict[str, tuple[str, ...]] = {}
    for group in synonym_groups:
        normalized = tuple(dict.fromkeys(t.lower().strip() for t in group if t.strip()))
        for token in normalized:
            lookup[token] = normalized
    return lookup


def build_fts5_match_expression(
    raw_query: str,
    synonym_lookup: dict[str, tuple[str, ...]] | None = None,
    max_tokens: int = 64,
) -> str:
    """
    Sanitize an arbitrary user query or stack trace into a safe FTS5 MATCH expression.

    Uses disjunctive (OR) matching across non-stopword tokens so natural-language
    symptom descriptions rank by BM25 TF-IDF overlap without failing when a single
    conversational word is absent. Each token is double-quoted so FTS5 operators
    (AND, OR, NOT, NEAR) or punctuation never cause syntax errors while still
    passing through the configured Porter stemmer.
    """
    raw_tokens = re.findall(r"[a-z0-9_]+", raw_query.lower())
    if not raw_tokens:
        return ""

    filtered = [t for t in raw_tokens if t not in STOPWORDS and len(t) > 1]
    base_tokens = filtered if filtered else raw_tokens

    deduped: list[str] = []
    seen: set[str] = set()
    for token in base_tokens:
        if token not in seen:
            seen.add(token)
            deduped.append(token)
        if len(deduped) >= max_tokens:
            break

    expanded_terms: list[str] = []
    seen_expanded: set[str] = set()
    for token in deduped:
        candidates = synonym_lookup.get(token, (token,)) if synonym_lookup else (token,)
        for cand in candidates:
            # Clean any whitespace/punctuation inside multi-word synonyms
            for sub in re.findall(r"[a-z0-9_]+", cand.lower()):
                if sub not in seen_expanded:
                    seen_expanded.add(sub)
                    expanded_terms.append(f'"{sub}"')

    return " OR ".join(expanded_terms)


class TicketRepository:
    """Data access object for SQLite tickets and FTS5 index."""

    def __init__(
        self,
        db_path: Path,
        synonym_groups: Sequence[Sequence[str]] = (),
    ) -> None:
        self._db_path = db_path
        self._synonym_lookup = build_synonym_lookup(synonym_groups)

    def _connect(self) -> sqlite3.Connection:
        if not self._db_path.exists():
            raise FileNotFoundError(
                f"SQLite knowledge base not found at '{self._db_path}'. Run 'python -m ingestion.ingest' first."
            )
        conn = sqlite3.connect(str(self._db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def count_tickets(self) -> int:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM tickets").fetchone()
            return int(row["cnt"]) if row else 0

    def count_by_category(self) -> dict[str, int]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT category, COUNT(*) AS cnt FROM tickets GROUP BY category"
            ).fetchall()
            return {str(r["category"]): int(r["cnt"]) for r in rows}

    def get_ticket_ids_by_category(self, category: str) -> set[str]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT ticket_id FROM tickets WHERE category = ?",
                (category,),
            ).fetchall()
            return {str(r["ticket_id"]) for r in rows}

    @staticmethod
    def _deserialize_row(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        links_raw = data.pop("ticket_links_json", "[]")
        related_raw = data.pop("related_tickets_json", "[]")
        try:
            data["ticket_links"] = json.loads(links_raw) if links_raw else []
        except json.JSONDecodeError:
            data["ticket_links"] = []
        try:
            data["related_tickets"] = json.loads(related_raw) if related_raw else []
        except json.JSONDecodeError:
            data["related_tickets"] = []
        data["ticket_url"] = data["ticket_links"][0] if data["ticket_links"] else None
        data["completed_solution"] = data.get("resolution", "")
        return data

    def get_by_id(self, ticket_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT * FROM tickets WHERE ticket_id = ?",
                (ticket_id,),
            ).fetchone()
            return self._deserialize_row(row) if row else None

    def get_by_ids(self, ticket_ids: Sequence[str]) -> dict[str, dict[str, Any]]:
        if not ticket_ids:
            return {}
        placeholders = ",".join("?" for _ in ticket_ids)
        with closing(self._connect()) as conn:
            rows = conn.execute(
                f"SELECT * FROM tickets WHERE ticket_id IN ({placeholders})",
                tuple(ticket_ids),
            ).fetchall()
            return {str(r["ticket_id"]): self._deserialize_row(r) for r in rows}

    def search_bm25(
        self,
        query: str,
        top_k: int = 30,
        category: str | None = None,
    ) -> list[tuple[str, float]]:
        """
        Execute BM25 search on FTS5 (title weighted 2.0, description weighted 1.0).
        Returns list of (ticket_id, positive_bm25_score) ordered best-first.
        """
        match_expr = build_fts5_match_expression(query, self._synonym_lookup)
        if not match_expr:
            return []

        with closing(self._connect()) as conn:
            if category:
                rows = conn.execute(
                    """
                    SELECT tickets_fts.ticket_id AS ticket_id,
                           bm25(tickets_fts, 2.0, 1.0) AS raw_bm25
                    FROM tickets_fts
                    JOIN tickets t ON t.ticket_id = tickets_fts.ticket_id
                    WHERE tickets_fts MATCH ? AND t.category = ?
                    ORDER BY raw_bm25 ASC
                    LIMIT ?
                    """,
                    (match_expr, category, top_k),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT ticket_id,
                           bm25(tickets_fts, 2.0, 1.0) AS raw_bm25
                    FROM tickets_fts
                    WHERE tickets_fts MATCH ?
                    ORDER BY raw_bm25 ASC
                    LIMIT ?
                    """,
                    (match_expr, top_k),
                ).fetchall()

        # SQLite FTS5 bm25() returns negative numbers where smaller is more relevant.
        return [(str(r["ticket_id"]), float(-r["raw_bm25"])) for r in rows]

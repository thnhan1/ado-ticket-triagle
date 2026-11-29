"""Hybrid search service combining SQLite FTS5 BM25 and Cosine Similarity via Reciprocal Rank Fusion."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from app.config import Settings
from app.repositories.ticket_repo import TicketRepository
from app.repositories.vector_repo import VectorRepository
from app.schemas import SearchResponse, SearchResultItem
from app.services.embedding_service import EmbedderProtocol

SearchMode = Literal["hybrid", "bm25", "vector"]


@dataclass
class RankedCandidate:
    ticket_id: str
    score: float
    similarity: float
    bm25_rank: int | None
    vector_rank: int | None
    ticket: dict[str, Any]


def reciprocal_rank_fusion(
    ranked_lists: list[list[str]],
    k: int = 60,
) -> list[tuple[str, float]]:
    """
    Merge multiple 1-based ranked ID lists using Reciprocal Rank Fusion:
        score(d) = sum(1.0 / (k + rank_m(d)))
    Ties are broken deterministically by earliest appearance.
    """
    scores: dict[str, float] = {}
    first_seen: dict[str, int] = {}
    counter = 0

    for id_list in ranked_lists:
        for rank_idx, doc_id in enumerate(id_list, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + (1.0 / (k + rank_idx))
            if doc_id not in first_seen:
                first_seen[doc_id] = counter
                counter += 1

    ordered = sorted(scores.items(), key=lambda item: (-item[1], first_seen[item[0]]))
    return ordered


class SearchService:
    """Executes BM25, Vector, and RRF Hybrid search over indexed ticket symptoms."""

    def __init__(
        self,
        ticket_repo: TicketRepository,
        vector_repo: VectorRepository,
        embedder: EmbedderProtocol,
        settings: Settings,
    ) -> None:
        self._ticket_repo = ticket_repo
        self._vector_repo = vector_repo
        self._embedder = embedder
        self._settings = settings

    def category_counts(self) -> dict[str, int]:
        """Return indexed ticket counts per category for class-imbalance calibration."""
        return self._ticket_repo.count_by_category()

    def retrieve_candidates(
        self,
        query: str,
        limit: int = 10,
        category: str | None = None,
        mode: SearchMode = "hybrid",
    ) -> list[RankedCandidate]:
        cleaned_query = query.strip()
        if not cleaned_query or limit <= 0:
            return []

        bm25_hits: list[tuple[str, float]] = []
        vector_hits: list[tuple[str, float]] = []
        query_vec = None

        if mode in ("hybrid", "bm25"):
            bm25_hits = self._ticket_repo.search_bm25(
                query=cleaned_query,
                top_k=max(self._settings.bm25_top_k, limit),
                category=category,
            )

        if mode in ("hybrid", "vector"):
            query_vec = self._embedder.embed_query(cleaned_query)
            allowed_ids = (
                self._ticket_repo.get_ticket_ids_by_category(category)
                if category
                else None
            )
            vector_hits = self._vector_repo.search_cosine(
                query_vec=query_vec,
                top_k=max(self._settings.vector_top_k, limit),
                allowed_ids=allowed_ids,
            )

        bm25_ranks = {tid: idx for idx, (tid, _) in enumerate(bm25_hits, start=1)}
        vector_ranks = {tid: idx for idx, (tid, _) in enumerate(vector_hits, start=1)}
        sim_map = {tid: sim for tid, sim in vector_hits}

        if mode == "bm25":
            merged = [(tid, score) for tid, score in bm25_hits[:limit]]
        elif mode == "vector":
            merged = [(tid, sim) for tid, sim in vector_hits[:limit]]
        else:
            bm25_ids = [tid for tid, _ in bm25_hits]
            vec_ids = [tid for tid, _ in vector_hits]
            merged = reciprocal_rank_fusion([bm25_ids, vec_ids], k=self._settings.rrf_k)[:limit]

        top_ids = [tid for tid, _ in merged]
        if not top_ids:
            return []

        # Backfill exact cosine similarity for any BM25-only hit when query_vec is available
        if query_vec is not None:
            missing_sim_ids = [tid for tid in top_ids if tid not in sim_map]
            if missing_sim_ids:
                sim_map.update(self._vector_repo.similarities_for_ids(query_vec, missing_sim_ids))

        tickets_by_id = self._ticket_repo.get_by_ids(top_ids)
        candidates: list[RankedCandidate] = []
        for tid, score in merged:
            ticket = tickets_by_id.get(tid)
            if not ticket:
                continue
            candidates.append(
                RankedCandidate(
                    ticket_id=tid,
                    score=round(float(score), 6),
                    similarity=round(float(sim_map.get(tid, 0.0)), 4),
                    bm25_rank=bm25_ranks.get(tid),
                    vector_rank=vector_ranks.get(tid),
                    ticket=ticket,
                )
            )
        return candidates

    def search(
        self,
        query: str,
        limit: int = 10,
        category: str | None = None,
        mode: SearchMode = "hybrid",
    ) -> SearchResponse:
        capped_limit = max(1, min(limit, self._settings.max_search_limit))
        candidates = self.retrieve_candidates(
            query=query,
            limit=capped_limit,
            category=category,
            mode=mode,
        )
        items = [
            SearchResultItem(
                ticket_id=c.ticket_id,
                title=c.ticket["title"],
                category=c.ticket["category"],
                subcategory=c.ticket.get("subcategory"),
                root_cause=c.ticket["root_cause"],
                workaround=c.ticket.get("workaround"),
                resolution=c.ticket["resolution"],
                completed_solution=c.ticket.get("completed_solution") or c.ticket["resolution"],
                score=c.score,
                ticket_url=c.ticket.get("ticket_url"),
                ticket_links=c.ticket.get("ticket_links", []),
                related_tickets=c.ticket.get("related_tickets", []),
            )
            for c in candidates
        ]
        return SearchResponse(
            query=query,
            category=category,
            count=len(items),
            results=items,
        )

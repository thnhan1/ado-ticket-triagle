"""Ticket classification service with keyword rules, anti-forced-classification gating, and duplicate detection."""

from __future__ import annotations

import math
import re
from collections import defaultdict

from app.config import Settings
from app.repositories.category_repo import CategoryRepository
from app.schemas import AlternativeCategory, ClassifyResponse, EvidenceTicket
from app.services.search_service import SearchService


def count_keyword_matches(text_lower: str, keywords: list[str]) -> int:
    """Count distinct category keywords matching at word-start boundaries."""
    hits = 0
    for kw in keywords:
        cleaned = kw.strip().lower()
        if not cleaned:
            continue
        pattern = r"\b" + re.escape(cleaned)
        if re.search(pattern, text_lower):
            hits += 1
    return hits


class ClassifyService:
    """
    Hybrid k-NN voting + deterministic keyword rules + calibrated confidence gate.

    Incorporates two safeguards from Augment Code's AI Ticket Triage patterns:
    1. Anti-Forced-Classification (Signal Strength Gate): scales relative vote share
       by absolute domain similarity / keyword evidence so out-of-domain or weak inputs
       never produce artificially high confidence.
    2. Semantic Duplicate Flag: highlights near-identical existing incidents when
       top cosine similarity exceeds duplicate_cosine_threshold (default 0.90).
    """

    def __init__(
        self,
        search_service: SearchService,
        category_repo: CategoryRepository,
        settings: Settings,
    ) -> None:
        self._search_service = search_service
        self._category_repo = category_repo
        self._settings = settings

    def classify(self, title: str, description: str) -> ClassifyResponse:
        symptom_query = f"{title.strip()}\n{description.strip()}"
        combined_lower = f"{title} {description}".lower()

        candidates = self._search_service.retrieve_candidates(
            query=symptom_query,
            limit=self._settings.classify_top_k,
            mode="hybrid",
        )

        categories = self._category_repo.list_all()
        cat_map = {c["id"]: c for c in categories}

        raw_scores: dict[str, float] = {c["id"]: 0.0 for c in categories}
        subcat_scores: dict[tuple[str, str], float] = defaultdict(float)
        kw_hits_by_cat: dict[str, int] = {}

        # 1. Excess-similarity squared voting with gentle 1/sqrt(rank) decay:
        # Preserves multi-neighbor k-NN consensus across top 3..5 while suppressing tail noise.
        baseline = 0.5 * self._settings.weak_signal_cosine_floor
        for rank_idx, cand in enumerate(candidates, start=1):
            cat_id = cand.ticket["category"]
            if cat_id not in raw_scores:
                continue
            excess_sim = max(0.0, cand.similarity - baseline)
            vote_weight = (cand.score * (excess_sim ** 2)) / math.sqrt(rank_idx)
            raw_scores[cat_id] += vote_weight

            subcat = cand.ticket.get("subcategory")
            if subcat:
                subcat_scores[(cat_id, subcat)] += vote_weight

        # 2. Deterministic keyword / prefix rule bonus from categories.yaml
        for cat in categories:
            cat_id = cat["id"]
            hits = count_keyword_matches(combined_lower, cat["keywords"])
            kw_hits_by_cat[cat_id] = hits
            if hits > 0:
                bonus = min(
                    self._settings.keyword_bonus_cap,
                    hits * self._settings.keyword_bonus_weight,
                )
                raw_scores[cat_id] += bonus

        # 3. Sort categories by raw score descending
        ranked_cats = sorted(raw_scores.items(), key=lambda item: -item[1])
        total_raw = sum(score for _, score in ranked_cats)

        max_sim = max((c.similarity for c in candidates), default=0.0)
        top_cat_id = ranked_cats[0][0]
        top_kw_hits = kw_hits_by_cat.get(top_cat_id, 0)

        # 4. Signal Strength Gate gamma in [0, 1] to prevent Forced Classification
        denom = max(1e-6, self._settings.strong_signal_cosine - self._settings.weak_signal_cosine_floor)
        sim_gate = (max_sim - self._settings.weak_signal_cosine_floor) / denom
        sim_gate = max(0.0, min(1.0, sim_gate))
        kw_gate = min(1.0, 0.40 * top_kw_hits)
        gamma = max(sim_gate, kw_gate)

        if total_raw <= 1e-12:
            calibrated = [(cid, 0.0) for cid, _ in ranked_cats]
        else:
            calibrated = [
                (cid, round((score / total_raw) * gamma, 4))
                for cid, score in ranked_cats
            ]

        best_cat_id, best_conf = calibrated[0]
        second_conf = calibrated[1][1] if len(calibrated) > 1 else 0.0
        best_cat_meta = cat_map[best_cat_id]

        # Best subcategory within winning category
        matching_subcats = [
            (sub, sc)
            for (cid, sub), sc in subcat_scores.items()
            if cid == best_cat_id and sc > 0
        ]
        best_subcat = (
            max(matching_subcats, key=lambda item: item[1])[0]
            if matching_subcats
            else None
        )

        # Top-3 total => primary category + up to 2 non-zero alternatives
        alternatives = [
            AlternativeCategory(
                category=cid,
                suggested_skill=cat_map[cid]["suggested_skill"],
                confidence=conf,
            )
            for cid, conf in calibrated[1:3]
            if conf > 0.0
        ]

        # Semantic duplicate check
        potential_duplicate = False
        duplicate_ticket_id: str | None = None
        if candidates:
            most_similar = max(candidates, key=lambda c: c.similarity)
            if most_similar.similarity >= self._settings.duplicate_cosine_threshold:
                potential_duplicate = True
                duplicate_ticket_id = most_similar.ticket_id

        # Human-in-the-loop escalation reasons
        review_reasons: list[str] = []
        if best_conf < self._settings.confidence_threshold:
            review_reasons.append("low_confidence")
        if (best_conf - second_conf) < self._settings.margin_threshold:
            review_reasons.append("narrow_margin")
        if gamma < 0.50:
            review_reasons.append("weak_domain_signal")

        evidence = [
            EvidenceTicket(
                ticket_id=c.ticket_id,
                title=c.ticket["title"],
                category=c.ticket["category"],
                subcategory=c.ticket.get("subcategory"),
                score=c.score,
                similarity=c.similarity,
            )
            for c in candidates[:5]
        ]

        return ClassifyResponse(
            category=best_cat_id,
            subcategory=best_subcat,
            suggested_skill=best_cat_meta["suggested_skill"],
            confidence=best_conf,
            alternatives=alternatives,
            evidence=evidence,
            potential_duplicate=potential_duplicate,
            duplicate_ticket_id=duplicate_ticket_id,
            requires_human_review=bool(review_reasons),
            review_reasons=review_reasons,
        )

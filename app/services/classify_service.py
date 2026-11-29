"""Ticket classification service with imbalance calibration, multi-label detection, and duplicate check."""

from __future__ import annotations

import math
import re
import statistics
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

    Enhancements:
    1. Class-Imbalance Mitigation: caps k-NN votes per category (top-3 neighbors) and
       applies smoothed inverse-frequency weighting so large categories cannot overwhelm
       minority categories by volume alone.
    2. Multi-Label Detection: populates `predicted_categories` and `is_multi_label` when
       an incident spans multiple subsystems simultaneously.
    3. Anti-Forced-Classification (Signal Strength Gate): scales relative vote share
       by absolute domain similarity / keyword evidence.
    4. Semantic Duplicate Flag: highlights near-identical existing incidents when
       top cosine similarity exceeds duplicate_cosine_threshold (default 0.90).
    """

    MAX_NEIGHBORS_PER_CATEGORY = 3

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
        cat_counts = self._search_service.category_counts()
        non_zero_counts = [cnt for cnt in cat_counts.values() if cnt > 0]
        median_count = statistics.median(non_zero_counts) if non_zero_counts else 1.0

        knn_scores: dict[str, float] = {c["id"]: 0.0 for c in categories}
        knn_votes_used: dict[str, int] = defaultdict(int)
        subcat_scores: dict[tuple[str, str], float] = defaultdict(float)
        kw_hits_by_cat: dict[str, int] = {}

        # 1. Excess-similarity squared voting capped at top-3 neighbors per category
        baseline = 0.5 * self._settings.weak_signal_cosine_floor
        for rank_idx, cand in enumerate(candidates, start=1):
            cat_id = cand.ticket["category"]
            if cat_id not in knn_scores:
                continue
            if knn_votes_used[cat_id] >= self.MAX_NEIGHBORS_PER_CATEGORY:
                continue
            knn_votes_used[cat_id] += 1

            excess_sim = max(0.0, cand.similarity - baseline)
            vote_weight = (cand.score * (excess_sim ** 2)) / math.sqrt(rank_idx)
            knn_scores[cat_id] += vote_weight

            subcat = cand.ticket.get("subcategory")
            if subcat:
                subcat_scores[(cat_id, subcat)] += vote_weight

        # Apply smoothed inverse-frequency balancing factor to k-NN scores
        raw_scores: dict[str, float] = {}
        for cat_id, knn_val in knn_scores.items():
            cnt = cat_counts.get(cat_id, 0)
            if cnt > 0 and median_count > 0:
                balance = max(0.55, min(1.65, (median_count / cnt) ** 0.35))
            else:
                balance = 1.0
            raw_scores[cat_id] = knn_val * balance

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

        # Multi-label detection: secondary categories that also carry strong signal
        predicted_categories = [best_cat_id]
        if gamma >= 0.45 and best_conf > 0.0:
            secondary_floor = max(0.22, 0.50 * best_conf)
            for cid, conf in calibrated[1:3]:
                if conf >= secondary_floor and (kw_hits_by_cat.get(cid, 0) > 0 or knn_votes_used.get(cid, 0) >= 1):
                    predicted_categories.append(cid)
        is_multi_label = len(predicted_categories) > 1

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
                ticket_url=c.ticket.get("ticket_url"),
                ticket_links=c.ticket.get("ticket_links", []),
            )
            for c in sorted(candidates[:5], key=lambda item: (-item.similarity, -item.score))
        ]

        return ClassifyResponse(
            category=best_cat_id,
            subcategory=best_subcat,
            suggested_skill=best_cat_meta["suggested_skill"],
            confidence=best_conf,
            predicted_categories=predicted_categories,
            is_multi_label=is_multi_label,
            alternatives=alternatives,
            evidence=evidence,
            potential_duplicate=potential_duplicate,
            duplicate_ticket_id=duplicate_ticket_id,
            requires_human_review=bool(review_reasons),
            review_reasons=review_reasons,
        )

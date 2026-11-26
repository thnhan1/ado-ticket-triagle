"""
Offline benchmark for AMS Knowledge Platform:
1. Search Recall@5 & MRR@5 across BM25, Vector, and Hybrid (RRF) on golden.jsonl.
2. Stratified 80/20 holdout Classification Top-1 / Top-3 accuracy, per-category accuracy,
   human-review rate, and anti-forced-classification out-of-domain rejection.
"""

from __future__ import annotations

import argparse
import json
import random
import tempfile
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from app.config import Settings, get_settings
from app.repositories.category_repo import CategoryRepository
from app.repositories.ticket_repo import TicketRepository
from app.repositories.vector_repo import VectorRepository
from app.services.classify_service import ClassifyService
from app.services.embedding_service import EmbedderProtocol, FastEmbedService
from app.services.search_service import SearchMode, SearchService
from ingestion.ingest import ingest_records
from ingestion.validate import load_and_validate_categories, load_and_validate_tickets

OUT_OF_DOMAIN_PROBES: tuple[tuple[str, str], ...] = (
    (
        "Dental insurance payroll deduction incorrect on November payslip",
        "Employee noticed $42 extra deducted for family dental coverage in Workday payroll portal.",
    ),
    (
        "3rd floor office espresso machine leaking water under tray",
        "Facilities request: kitchen coffee grinder makes loud buzzing noise and puddles on counter.",
    ),
    (
        "MacBook Pro USB-C charger replacement request for new hire",
        "Need 96W power adapter shipped to home address before onboarding orientation Monday.",
    ),
)


def percentile_ms(samples_ms: list[float], pct: float) -> float:
    if not samples_ms:
        return 0.0
    return float(np.percentile(np.asarray(samples_ms, dtype=np.float64), pct))


def load_golden_queries(golden_path: Path) -> list[dict[str, Any]]:
    queries: list[dict[str, Any]] = []
    with golden_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                queries.append(json.loads(stripped))
    return queries


def evaluate_search(
    search_service: SearchService,
    golden_queries: list[dict[str, Any]],
    k: int = 5,
) -> dict[str, dict[str, float]]:
    modes: tuple[SearchMode, ...] = ("bm25", "vector", "hybrid")
    summary: dict[str, dict[str, float]] = {}

    # Warm up embedder once before timing
    if golden_queries:
        search_service.search(golden_queries[0]["query"], limit=k, mode="hybrid")

    for mode in modes:
        hits_any = 0
        recall_fractions: list[float] = []
        reciprocal_ranks: list[float] = []
        latencies_ms: list[float] = []

        for item in golden_queries:
            q = item["query"]
            expected = set(item["expected_ids"])

            t0 = time.perf_counter()
            resp = search_service.search(query=q, limit=k, mode=mode)
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

            returned_ids = [r.ticket_id for r in resp.results[:k]]
            matched = [tid for tid in returned_ids if tid in expected]

            if matched:
                hits_any += 1
                first_rank = next(
                    idx for idx, tid in enumerate(returned_ids, start=1) if tid in expected
                )
                reciprocal_ranks.append(1.0 / first_rank)
            else:
                reciprocal_ranks.append(0.0)

            denom = max(1, min(k, len(expected)))
            recall_fractions.append(len(matched) / denom)

        n = max(1, len(golden_queries))
        summary[mode] = {
            "queries": len(golden_queries),
            "recall_at_5": round(hits_any / n, 4),
            "strict_recall_at_5": round(float(np.mean(recall_fractions)), 4),
            "mrr_at_5": round(float(np.mean(reciprocal_ranks)), 4),
            "p50_ms": round(percentile_ms(latencies_ms, 50), 2),
            "p95_ms": round(percentile_ms(latencies_ms, 95), 2),
        }

    return summary


def stratified_split(
    tickets: list[dict[str, Any]],
    test_ratio: float = 0.20,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rng = random.Random(seed)
    by_cat: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in tickets:
        by_cat[t["category"]].append(t)

    train: list[dict[str, Any]] = []
    test: list[dict[str, Any]] = []
    for cat_id in sorted(by_cat.keys()):
        items = list(by_cat[cat_id])
        rng.shuffle(items)
        n_test = max(1, round(len(items) * test_ratio))
        if len(items) - n_test < 1:
            n_test = 0
        test.extend(items[:n_test])
        train.extend(items[n_test:])

    return train, test


def evaluate_classify(
    tickets: list[dict[str, Any]],
    categories_path: Path,
    embedder: EmbedderProtocol,
    settings: Settings,
    seed: int = 42,
) -> dict[str, Any]:
    train_tickets, test_tickets = stratified_split(tickets, test_ratio=0.20, seed=seed)

    with tempfile.TemporaryDirectory(prefix="ams_eval_") as tmp_str:
        tmp_dir = Path(tmp_str)
        ingest_records(
            tickets=train_tickets,
            out_dir=tmp_dir,
            embedder=embedder,
            version=settings.version,
        )

        ticket_repo = TicketRepository(tmp_dir / "ams_kb.db", synonym_groups=settings.synonym_groups)
        vector_repo = VectorRepository(
            tmp_dir / "embeddings.npy",
            tmp_dir / "ids.json",
            tmp_dir / "meta.json",
        )
        category_repo = CategoryRepository(categories_path)
        search_svc = SearchService(
            ticket_repo=ticket_repo,
            vector_repo=vector_repo,
            embedder=embedder,
            settings=settings,
        )
        classify_svc = ClassifyService(
            search_service=search_svc,
            category_repo=category_repo,
            settings=settings,
        )

        top1_correct = 0
        top3_correct = 0
        review_flagged = 0
        latencies_ms: list[float] = []
        per_cat_stats: dict[str, dict[str, int]] = defaultdict(
            lambda: {"total": 0, "top1": 0, "top3": 0, "review": 0}
        )

        for t in test_tickets:
            truth = t["category"]
            t0 = time.perf_counter()
            pred = classify_svc.classify(title=t["title"], description=t["description"])
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

            top3_preds = [pred.category] + [alt.category for alt in pred.alternatives]
            is_top1 = pred.category == truth
            is_top3 = truth in top3_preds

            if is_top1:
                top1_correct += 1
            if is_top3:
                top3_correct += 1
            if pred.requires_human_review:
                review_flagged += 1

            st = per_cat_stats[truth]
            st["total"] += 1
            st["top1"] += int(is_top1)
            st["top3"] += int(is_top3)
            st["review"] += int(pred.requires_human_review)

        # Out-of-domain probes (should trigger requires_human_review = True)
        ood_flagged = 0
        ood_confidences: list[float] = []
        for title, desc in OUT_OF_DOMAIN_PROBES:
            res = classify_svc.classify(title=title, description=desc)
            ood_confidences.append(res.confidence)
            if res.requires_human_review:
                ood_flagged += 1

    n_test = max(1, len(test_tickets))
    per_category_report = {
        cat_id: {
            "test_count": st["total"],
            "top1_accuracy": round(st["top1"] / max(1, st["total"]), 4),
            "top3_accuracy": round(st["top3"] / max(1, st["total"]), 4),
            "human_review_rate": round(st["review"] / max(1, st["total"]), 4),
        }
        for cat_id, st in sorted(per_cat_stats.items())
    }

    return {
        "train_count": len(train_tickets),
        "test_count": len(test_tickets),
        "top1_accuracy": round(top1_correct / n_test, 4),
        "top3_accuracy": round(top3_correct / n_test, 4),
        "human_review_rate": round(review_flagged / n_test, 4),
        "p50_ms": round(percentile_ms(latencies_ms, 50), 2),
        "p95_ms": round(percentile_ms(latencies_ms, 95), 2),
        "ood_probes_flagged": f"{ood_flagged}/{len(OUT_OF_DOMAIN_PROBES)}",
        "ood_max_confidence": round(max(ood_confidences, default=0.0), 4),
        "per_category": per_category_report,
    }


def print_report(search_metrics: dict[str, dict[str, float]], cls_metrics: dict[str, Any]) -> None:
    print("\n" + "=" * 76)
    print("AMS KNOWLEDGE PLATFORM — EVALUATION REPORT")
    print("=" * 76)

    print("\n1. SEARCH BENCHMARK (Golden Set)")
    print("-" * 76)
    print(f"{'Mode':<12} | {'Recall@5':>10} | {'MRR@5':>10} | {'p50 (ms)':>10} | {'p95 (ms)':>10}")
    print("-" * 76)
    for mode in ("bm25", "vector", "hybrid"):
        m = search_metrics[mode]
        print(
            f"{mode.upper():<12} | "
            f"{m['recall_at_5'] * 100:>9.1f}% | "
            f"{m['mrr_at_5']:>10.3f} | "
            f"{m['p50_ms']:>10.2f} | "
            f"{m['p95_ms']:>10.2f}"
        )

    print("\n2. CLASSIFICATION BENCHMARK (80/20 Stratified Holdout, No Leakage)")
    print("-" * 76)
    print(
        f"Train / Test Split : {cls_metrics['train_count']} train / {cls_metrics['test_count']} test\n"
        f"Top-1 Accuracy     : {cls_metrics['top1_accuracy'] * 100:.1f}%  (MVP target >= 75.0%)\n"
        f"Top-3 Accuracy     : {cls_metrics['top3_accuracy'] * 100:.1f}%  (MVP target >= 90.0%)\n"
        f"Human Review Rate  : {cls_metrics['human_review_rate'] * 100:.1f}%\n"
        f"Latency p50 / p95  : {cls_metrics['p50_ms']:.2f} ms / {cls_metrics['p95_ms']:.2f} ms  (MVP target < 300 ms)\n"
        f"OOD Guardrail      : {cls_metrics['ood_probes_flagged']} unrelated probes routed to human review "
        f"(max conf={cls_metrics['ood_max_confidence']:.3f})"
    )

    print("\nPer-Category Breakdown:")
    print(f"{'Category':<20} | {'Test N':>6} | {'Top-1':>9} | {'Top-3':>9} | {'Review Rate':>12}")
    print("-" * 68)
    for cat_id, st in cls_metrics["per_category"].items():
        print(
            f"{cat_id:<20} | "
            f"{st['test_count']:>6} | "
            f"{st['top1_accuracy'] * 100:>8.1f}% | "
            f"{st['top3_accuracy'] * 100:>8.1f}% | "
            f"{st['human_review_rate'] * 100:>11.1f}%"
        )
    print("=" * 76 + "\n")


def main() -> None:
    cfg = get_settings()
    parser = argparse.ArgumentParser(description="Evaluate AMS Knowledge Platform search and classification.")
    parser.add_argument("--golden", type=Path, default=cfg.golden_path, help="Path to golden.jsonl")
    parser.add_argument("--tickets", type=Path, default=None, help="Path to tickets.jsonl")
    parser.add_argument("--categories", type=Path, default=cfg.categories_path, help="Path to categories.yaml")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for 80/20 split")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional path to save JSON report")
    args = parser.parse_args()

    resolved_tickets = (
        args.tickets
        if args.tickets is not None
        else (cfg.tickets_path if cfg.tickets_path.exists() else cfg.sample_tickets_path)
    )
    categories_by_id = load_and_validate_categories(args.categories)
    tickets = load_and_validate_tickets(resolved_tickets, categories_by_id)
    golden_queries = load_golden_queries(args.golden)

    embedder = FastEmbedService(model_name=cfg.embedding_model, cache_dir=cfg.embedding_cache_dir)

    # Ensure search evaluation runs against a fresh index of the target tickets
    with tempfile.TemporaryDirectory(prefix="ams_search_eval_") as search_tmp:
        tmp_path = Path(search_tmp)
        ingest_records(tickets=tickets, out_dir=tmp_path, embedder=embedder, version=cfg.version)
        t_repo = TicketRepository(tmp_path / "ams_kb.db", synonym_groups=cfg.synonym_groups)
        v_repo = VectorRepository(tmp_path / "embeddings.npy", tmp_path / "ids.json", tmp_path / "meta.json")
        s_svc = SearchService(ticket_repo=t_repo, vector_repo=v_repo, embedder=embedder, settings=cfg)
        search_metrics = evaluate_search(s_svc, golden_queries, k=5)

    cls_metrics = evaluate_classify(
        tickets=tickets,
        categories_path=args.categories,
        embedder=embedder,
        settings=cfg,
        seed=args.seed,
    )

    print_report(search_metrics, cls_metrics)

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        payload = {"search": search_metrics, "classify": cls_metrics}
        args.json_out.write_text(json.dumps(payload, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

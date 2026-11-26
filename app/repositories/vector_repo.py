"""NumPy brute-force vector repository for normalized embeddings."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np


class VectorRepository:
    """In-memory normalized embedding index backed by embeddings.npy and ids.json."""

    def __init__(self, embeddings_path: Path, ids_path: Path, meta_path: Path | None = None) -> None:
        if not embeddings_path.exists() or not ids_path.exists():
            raise FileNotFoundError(
                f"Vector index files not found ({embeddings_path}, {ids_path}). "
                "Run 'python -m ingestion.ingest' first."
            )

        self._embeddings: np.ndarray = np.load(str(embeddings_path)).astype(np.float32)
        self._ids: list[str] = json.loads(ids_path.read_text(encoding="utf-8"))
        if self._embeddings.shape[0] != len(self._ids):
            raise ValueError(
                f"Embeddings row count ({self._embeddings.shape[0]}) does not match ids count ({len(self._ids)})."
            )

        self._id_to_index: dict[str, int] = {tid: idx for idx, tid in enumerate(self._ids)}
        self._meta: dict[str, Any] = {}
        if meta_path and meta_path.exists():
            self._meta = json.loads(meta_path.read_text(encoding="utf-8"))

    @property
    def meta(self) -> dict[str, Any]:
        return self._meta

    @property
    def size(self) -> int:
        return len(self._ids)

    def search_cosine(
        self,
        query_vec: np.ndarray,
        top_k: int = 30,
        allowed_ids: set[str] | None = None,
    ) -> list[tuple[str, float]]:
        """
        Compute exact cosine similarity via dot product on L2-normalized vectors.
        Returns list of (ticket_id, cosine_similarity) sorted descending.
        """
        if self._embeddings.size == 0 or top_k <= 0:
            return []

        q = np.asarray(query_vec, dtype=np.float32).reshape(-1)
        scores = self._embeddings @ q

        if allowed_ids is not None:
            if not allowed_ids:
                return []
            mask = np.array([tid in allowed_ids for tid in self._ids], dtype=bool)
            if not np.any(mask):
                return []
            scores = np.where(mask, scores, -np.inf)
            valid_count = int(np.sum(mask))
        else:
            valid_count = len(self._ids)

        k = min(top_k, valid_count)
        if k <= 0:
            return []

        top_indices = np.argpartition(-scores, k - 1)[:k]
        sorted_indices = top_indices[np.argsort(-scores[top_indices])]
        return [(self._ids[int(i)], float(scores[int(i)])) for i in sorted_indices]

    def similarities_for_ids(self, query_vec: np.ndarray, ticket_ids: Sequence[str]) -> dict[str, float]:
        """Compute exact cosine similarities for specific ticket IDs."""
        if not ticket_ids or self._embeddings.size == 0:
            return {}
        q = np.asarray(query_vec, dtype=np.float32).reshape(-1)
        out: dict[str, float] = {}
        for tid in ticket_ids:
            idx = self._id_to_index.get(tid)
            if idx is not None:
                out[tid] = float(np.dot(self._embeddings[idx], q))
        return out

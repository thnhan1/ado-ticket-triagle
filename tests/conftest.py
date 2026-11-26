"""Shared pytest fixtures and deterministic test embedder."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Sequence

import numpy as np
import pytest

from app.config import Settings
from app.services.embedding_service import l2_normalize
from ingestion.ingest import ingest_knowledge_base


class DeterministicTestEmbedder:
    """Fast, deterministic feature-hashing embedder for isolated unit tests."""

    def __init__(self, dim: int = 128) -> None:
        self._dim = dim

    @property
    def model_name(self) -> str:
        return "deterministic-test-embedder-v1"

    def _encode_one(self, text: str) -> np.ndarray:
        vec = np.zeros(self._dim, dtype=np.float32)
        tokens = re.findall(r"[a-z0-9_]+", text.lower())
        for tok in tokens:
            digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % self._dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign
        return l2_normalize(vec)

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self._dim), dtype=np.float32)
        return np.vstack([self._encode_one(t) for t in texts]).astype(np.float32)

    def embed_query(self, text: str) -> np.ndarray:
        return self._encode_one(text)


@pytest.fixture()
def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture()
def sample_kb_settings(tmp_path: Path, project_root: Path) -> tuple[Settings, DeterministicTestEmbedder]:
    data_dir = tmp_path / "data"
    categories_path = project_root / "knowledge" / "categories.yaml"
    sample_tickets = project_root / "knowledge" / "tickets.sample.jsonl"
    embedder = DeterministicTestEmbedder(dim=128)

    settings = Settings(
        data_dir=data_dir,
        categories_path=categories_path,
        tickets_path=sample_tickets,
        sample_tickets_path=sample_tickets,
        weak_signal_cosine_floor=0.15,
        strong_signal_cosine=0.45,
    )
    ingest_knowledge_base(
        tickets_path=sample_tickets,
        categories_path=categories_path,
        out_dir=data_dir,
        embedder=embedder,
        settings=settings,
    )
    return settings, embedder

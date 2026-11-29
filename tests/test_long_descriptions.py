"""Unit tests for long-description BM25 token budget and chunked mean-pooled embeddings."""

from __future__ import annotations

import numpy as np

from app.repositories.ticket_repo import build_fts5_match_expression
from app.services.embedding_service import FastEmbedService, chunk_text_by_words


class _FakeTextEmbedding:
    """Minimal fastembed.TextEmbedding test double recording received chunks."""

    def __init__(self, dim: int = 8) -> None:
        self.dim = dim
        self.embed_calls: list[list[str]] = []
        self.query_calls: list[list[str]] = []

    def _vec_for(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dim, dtype=np.float32)
        for idx, ch in enumerate(text.encode("utf-8")):
            vec[idx % self.dim] += (ch % 17) + 1.0
        return vec

    def embed(self, texts):
        batch = list(texts)
        self.embed_calls.append(batch)
        return [self._vec_for(t) for t in batch]

    def query_embed(self, texts):
        batch = list(texts) if not isinstance(texts, str) else [texts]
        self.query_calls.append(batch)
        return [self._vec_for(t) for t in batch]


def test_bm25_match_expression_keeps_late_tokens_up_to_64() -> None:
    filler = " ".join(f"fillerword{i}" for i in range(45))
    query = f"Expected behavior paragraph {filler} NullPointerException SegmentNotFoundException"
    expr = build_fts5_match_expression(query)
    assert '"nullpointerexception"' in expr
    assert '"segmentnotfoundexception"' in expr


def test_chunk_text_by_words_preserves_title_on_long_descriptions() -> None:
    short = "Short title\nJust a brief symptom."
    assert chunk_text_by_words(short, max_words=260, overlap_words=40) == [short]

    body = " ".join(f"word{i}" for i in range(600))
    long_text = f"Dispatcher stale HTML\n{body}"
    chunks = chunk_text_by_words(long_text, max_words=260, overlap_words=40)
    assert len(chunks) >= 3
    assert all(chunk.startswith("Dispatcher stale HTML\n") for chunk in chunks)
    assert "word599" in chunks[-1]


def test_fastembed_service_pools_long_documents_and_queries() -> None:
    fake_model = _FakeTextEmbedding(dim=16)
    svc = FastEmbedService(max_words_per_chunk=50, chunk_overlap_words=10)
    svc._model = fake_model

    long_doc = "Oak traversal warning\n" + " ".join(f"tok{i}" for i in range(140))
    short_doc = "SAML login loop\nOkta redirects endlessly"

    doc_vecs = svc.embed_documents([short_doc, long_doc])
    assert doc_vecs.shape == (2, 16)
    assert np.allclose(np.linalg.norm(doc_vecs, axis=1), 1.0, atol=1e-5)
    assert len(fake_model.embed_calls[0]) > 2  # long_doc was split into multiple chunks

    q_vec = svc.embed_query(long_doc)
    assert q_vec.shape == (16,)
    assert np.isclose(np.linalg.norm(q_vec), 1.0, atol=1e-5)
    assert len(fake_model.query_calls[0]) > 1

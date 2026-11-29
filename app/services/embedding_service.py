"""ONNX CPU embedding service powered by fastembed."""

from __future__ import annotations

from typing import Protocol, Sequence

import numpy as np


class EmbedderProtocol(Protocol):
    """Protocol for text embedding providers (enables lightweight test doubles)."""

    @property
    def model_name(self) -> str: ...

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray: ...

    def embed_query(self, text: str) -> np.ndarray: ...


def l2_normalize(matrix: np.ndarray) -> np.ndarray:
    """L2-normalize a 1D or 2D float32 array safely."""
    arr = np.asarray(matrix, dtype=np.float32)
    if arr.ndim == 1:
        norm = float(np.linalg.norm(arr))
        return arr / norm if norm > 1e-12 else arr
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms = np.where(norms > 1e-12, norms, 1.0)
    return (arr / norms).astype(np.float32)


def chunk_text_by_words(
    text: str,
    max_words: int = 260,
    overlap_words: int = 40,
) -> list[str]:
    """
    Split long symptom descriptions into overlapping chunks that fit safely inside
    512-token embedding models (e.g. bge-small-en-v1.5). Preserves the first line
    (typically the ticket title) as a prefix on subsequent chunks so context is kept.
    """
    cleaned = text.strip()
    if not cleaned:
        return [""]

    words = cleaned.split()
    if len(words) <= max_words:
        return [cleaned]

    lines = cleaned.splitlines()
    title_prefix = ""
    body_words = words
    if len(lines) > 1:
        first_line = lines[0].strip()
        first_words = first_line.split()
        if 0 < len(first_words) <= 30:
            title_prefix = first_line
            body_text = "\n".join(lines[1:]).strip()
            body_words = body_text.split() if body_text else []

    if not body_words:
        return [cleaned]

    prefix_len = len(title_prefix.split()) if title_prefix else 0
    chunk_body_cap = max(32, max_words - prefix_len)
    step = max(16, chunk_body_cap - overlap_words)

    chunks: list[str] = []
    start = 0
    while start < len(body_words):
        end = min(len(body_words), start + chunk_body_cap)
        segment = " ".join(body_words[start:end])
        chunks.append(f"{title_prefix}\n{segment}" if title_prefix else segment)
        if end >= len(body_words):
            break
        start += step

    return chunks


class FastEmbedService:
    """Wrapper around fastembed.TextEmbedding returning L2-normalized float32 vectors."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-small-en-v1.5",
        cache_dir: str | None = None,
        max_words_per_chunk: int = 260,
        chunk_overlap_words: int = 40,
    ) -> None:
        self._model_name = model_name
        self._cache_dir = cache_dir
        self._max_words = max_words_per_chunk
        self._overlap_words = chunk_overlap_words
        self._model = None

    @property
    def model_name(self) -> str:
        return self._model_name

    def _ensure_model(self):
        if self._model is None:
            from fastembed import TextEmbedding

            kwargs = {"model_name": self._model_name}
            if self._cache_dir:
                kwargs["cache_dir"] = self._cache_dir
            self._model = TextEmbedding(**kwargs)
        return self._model

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, 0), dtype=np.float32)

        model = self._ensure_model()
        all_chunks: list[str] = []
        slices: list[tuple[int, int]] = []
        for text in texts:
            chunks = chunk_text_by_words(text, self._max_words, self._overlap_words)
            start = len(all_chunks)
            all_chunks.extend(chunks)
            slices.append((start, len(all_chunks)))

        chunk_vecs = np.vstack(list(model.embed(all_chunks))).astype(np.float32)
        chunk_vecs = l2_normalize(chunk_vecs)

        pooled = np.vstack(
            [chunk_vecs[start:end].mean(axis=0) for start, end in slices]
        ).astype(np.float32)
        return l2_normalize(pooled)

    def embed_query(self, text: str) -> np.ndarray:
        model = self._ensure_model()
        chunks = chunk_text_by_words(text, self._max_words, self._overlap_words)
        # query_embed applies model-specific query prefix if applicable (e.g. BGE models)
        chunk_vecs = np.vstack(list(model.query_embed(chunks))).astype(np.float32)
        chunk_vecs = l2_normalize(chunk_vecs)
        pooled = chunk_vecs.mean(axis=0)
        return l2_normalize(pooled)

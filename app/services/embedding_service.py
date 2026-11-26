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


class FastEmbedService:
    """Wrapper around fastembed.TextEmbedding returning L2-normalized float32 vectors."""

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5", cache_dir: str | None = None) -> None:
        self._model_name = model_name
        self._cache_dir = cache_dir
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
        vectors = list(model.embed(list(texts)))
        arr = np.vstack(vectors).astype(np.float32)
        return l2_normalize(arr)

    def embed_query(self, text: str) -> np.ndarray:
        model = self._ensure_model()
        # query_embed applies model-specific query prefix if applicable (e.g. BGE models)
        vectors = list(model.query_embed(text))
        vec = np.asarray(vectors[0], dtype=np.float32)
        return l2_normalize(vec)

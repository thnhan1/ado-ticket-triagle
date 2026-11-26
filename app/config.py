"""Centralized configuration for AMS Knowledge Platform."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_AEM_SYNONYM_GROUPS: tuple[tuple[str, ...], ...] = (
    ("flush", "invalidate", "invalidation", "purge", "statfile"),
    ("activate", "activation", "replicate", "replication", "publish", "distribute"),
    ("dispatcher", "mod_dispatcher", "httpd", "apache", "cdn", "edge"),
    ("osgi", "bundle", "felix", "scr", "component"),
    ("oak", "jcr", "lucene", "index", "traversal", "xpath", "sql2"),
    ("dam", "asset", "rendition", "workflow", "launcher"),
    ("saml", "sso", "ims", "login", "authentication"),
    ("acl", "cug", "permission", "unauthorized", "forbidden"),
)


@dataclass(frozen=True)
class Settings:
    """Application and algorithm settings with environment overrides."""

    version: str = "0.1.0"
    data_dir: Path = field(
        default_factory=lambda: Path(os.getenv("AMS_DATA_DIR", str(PROJECT_ROOT / "data")))
    )
    categories_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("AMS_CATEGORIES_PATH", str(PROJECT_ROOT / "knowledge" / "categories.yaml"))
        )
    )
    tickets_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("AMS_TICKETS_PATH", str(PROJECT_ROOT / "knowledge" / "tickets.jsonl"))
        )
    )
    sample_tickets_path: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "AMS_SAMPLE_TICKETS_PATH",
                str(PROJECT_ROOT / "knowledge" / "tickets.sample.jsonl"),
            )
        )
    )
    golden_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("AMS_GOLDEN_PATH", str(PROJECT_ROOT / "knowledge" / "golden.jsonl"))
        )
    )
    embedding_model: str = field(
        default_factory=lambda: os.getenv("AMS_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    )
    embedding_cache_dir: str | None = field(
        default_factory=lambda: os.getenv("AMS_EMBEDDING_CACHE_DIR") or None
    )

    # Search parameters
    bm25_top_k: int = 30
    vector_top_k: int = 30
    rrf_k: int = 60
    default_search_limit: int = 10
    max_search_limit: int = 50
    synonym_groups: tuple[tuple[str, ...], ...] = DEFAULT_AEM_SYNONYM_GROUPS

    # Classification parameters
    classify_top_k: int = 10
    keyword_bonus_weight: float = 0.003
    keyword_bonus_cap: float = 0.009
    confidence_threshold: float = float(os.getenv("AMS_CONFIDENCE_THRESHOLD", "0.60"))
    margin_threshold: float = float(os.getenv("AMS_MARGIN_THRESHOLD", "0.15"))
    weak_signal_cosine_floor: float = float(os.getenv("AMS_WEAK_SIGNAL_FLOOR", "0.55"))
    strong_signal_cosine: float = float(os.getenv("AMS_STRONG_SIGNAL_COSINE", "0.72"))
    duplicate_cosine_threshold: float = float(os.getenv("AMS_DUPLICATE_THRESHOLD", "0.90"))

    @property
    def db_path(self) -> Path:
        return self.data_dir / "ams_kb.db"

    @property
    def embeddings_path(self) -> Path:
        return self.data_dir / "embeddings.npy"

    @property
    def ids_path(self) -> Path:
        return self.data_dir / "ids.json"

    @property
    def meta_path(self) -> Path:
        return self.data_dir / "meta.json"


def get_settings() -> Settings:
    """Create a fresh Settings instance (respects current environment variables)."""
    return Settings()

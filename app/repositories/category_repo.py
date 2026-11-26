"""Category taxonomy repository backed by categories.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ingestion.validate import load_and_validate_categories


class CategoryRepository:
    """Loads validated category definitions from categories.yaml."""

    def __init__(self, categories_path: Path) -> None:
        self._categories_path = categories_path
        self._categories_by_id: dict[str, dict[str, Any]] = load_and_validate_categories(categories_path)

    def list_all(self) -> list[dict[str, Any]]:
        return list(self._categories_by_id.values())

    def get_by_id(self, category_id: str) -> dict[str, Any] | None:
        return self._categories_by_id.get(category_id)

    def exists(self, category_id: str) -> bool:
        return category_id in self._categories_by_id

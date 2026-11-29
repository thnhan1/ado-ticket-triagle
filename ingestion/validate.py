"""Data contract validation for categories.yaml and tickets.jsonl."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

REQUIRED_TICKET_FIELDS: tuple[str, ...] = (
    "ticket_id",
    "title",
    "description",
    "category",
    "root_cause",
    "resolution",
)

REQUIRED_CATEGORY_FIELDS: tuple[str, ...] = (
    "id",
    "name",
    "description",
    "keywords",
    "suggested_skill",
    "subcategories",
)


class DataValidationError(ValueError):
    """Raised when categories.yaml or tickets.jsonl violates the data contract."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        preview = "\n  - ".join(errors[:20])
        suffix = f"\n  ... and {len(errors) - 20} more error(s)" if len(errors) > 20 else ""
        super().__init__(f"Data validation failed with {len(errors)} error(s):\n  - {preview}{suffix}")


def load_and_validate_categories(categories_path: Path) -> dict[str, dict[str, Any]]:
    """Validate categories.yaml and return a mapping keyed by category id."""
    if not categories_path.exists():
        raise FileNotFoundError(f"Categories file not found: {categories_path}")

    raw = yaml.safe_load(categories_path.read_text(encoding="utf-8"))
    errors: list[str] = []

    if not isinstance(raw, list) or not raw:
        raise DataValidationError(["categories.yaml must contain a non-empty YAML list of categories."])

    categories_by_id: dict[str, dict[str, Any]] = {}
    for idx, entry in enumerate(raw, start=1):
        if not isinstance(entry, dict):
            errors.append(f"categories.yaml item #{idx}: expected mapping, got {type(entry).__name__}.")
            continue

        missing = [f for f in REQUIRED_CATEGORY_FIELDS if f not in entry]
        if missing:
            errors.append(f"categories.yaml item #{idx}: missing required field(s): {', '.join(missing)}.")
            continue

        cat_id = str(entry["id"]).strip()
        if not cat_id:
            errors.append(f"categories.yaml item #{idx}: 'id' must not be empty.")
            continue
        if cat_id in categories_by_id:
            errors.append(f"categories.yaml item #{idx}: duplicate category id '{cat_id}'.")
            continue

        if not isinstance(entry["keywords"], list) or not all(isinstance(k, str) for k in entry["keywords"]):
            errors.append(f"categories.yaml '{cat_id}': 'keywords' must be a list of strings.")
        if not isinstance(entry["subcategories"], list) or not all(
            isinstance(s, str) for s in entry["subcategories"]
        ):
            errors.append(f"categories.yaml '{cat_id}': 'subcategories' must be a list of strings.")
        if not str(entry["name"]).strip() or not str(entry["description"]).strip():
            errors.append(f"categories.yaml '{cat_id}': 'name' and 'description' must be non-empty strings.")
        if not str(entry["suggested_skill"]).strip():
            errors.append(f"categories.yaml '{cat_id}': 'suggested_skill' must be a non-empty string.")

        categories_by_id[cat_id] = {
            "id": cat_id,
            "name": str(entry["name"]).strip(),
            "description": str(entry["description"]).strip(),
            "keywords": [k.strip() for k in entry["keywords"] if isinstance(k, str) and k.strip()],
            "suggested_skill": str(entry["suggested_skill"]).strip(),
            "subcategories": [s.strip() for s in entry["subcategories"] if isinstance(s, str) and s.strip()],
        }

    if errors:
        raise DataValidationError(errors)
    return categories_by_id


def load_and_validate_tickets(
    tickets_path: Path, categories_by_id: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Validate tickets.jsonl against required fields and categories.yaml."""
    if not tickets_path.exists():
        raise FileNotFoundError(f"Tickets file not found: {tickets_path}")

    errors: list[str] = []
    tickets: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    with tickets_path.open("r", encoding="utf-8") as handle:
        for line_no, raw_line in enumerate(handle, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue

            try:
                record = json.loads(stripped)
            except json.JSONDecodeError as exc:
                errors.append(f"Line {line_no}: invalid JSON ({exc.msg}).")
                continue

            if not isinstance(record, dict):
                errors.append(f"Line {line_no}: JSON record must be an object.")
                continue

            line_has_error = False
            for req_field in REQUIRED_TICKET_FIELDS:
                val = record.get(req_field)
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"Line {line_no}: required field '{req_field}' is missing or empty.")
                    line_has_error = True

            if line_has_error:
                continue

            ticket_id = record["ticket_id"].strip()
            if ticket_id in seen_ids:
                errors.append(f"Line {line_no}: duplicate ticket_id '{ticket_id}'.")
                continue
            seen_ids.add(ticket_id)

            category = record["category"].strip()
            if category not in categories_by_id:
                valid = ", ".join(sorted(categories_by_id.keys()))
                errors.append(
                    f"Line {line_no} ({ticket_id}): unknown category '{category}' (valid: {valid})."
                )
                continue

            subcategory_raw = record.get("subcategory")
            subcategory = str(subcategory_raw).strip() if subcategory_raw is not None else None
            if subcategory:
                allowed_subs = categories_by_id[category]["subcategories"]
                if allowed_subs and subcategory not in allowed_subs:
                    errors.append(
                        f"Line {line_no} ({ticket_id}): unknown subcategory '{subcategory}' "
                        f"for category '{category}' (allowed: {', '.join(allowed_subs)})."
                    )
                    continue

            ticket_links_raw = record.get("ticket_links", [])
            if ticket_links_raw is None:
                ticket_links_raw = []
            if not isinstance(ticket_links_raw, list) or not all(
                isinstance(u, str) and u.strip() for u in ticket_links_raw
            ):
                errors.append(
                    f"Line {line_no} ({ticket_id}): 'ticket_links' must be a list of non-empty strings."
                )
                continue

            related_raw = record.get("related_tickets", [])
            if related_raw is None:
                related_raw = []
            if not isinstance(related_raw, list) or not all(
                isinstance(r, str) and r.strip() for r in related_raw
            ):
                errors.append(
                    f"Line {line_no} ({ticket_id}): 'related_tickets' must be a list of non-empty strings."
                )
                continue

            workaround_raw = record.get("workaround")
            workaround = str(workaround_raw).strip() if workaround_raw is not None else None

            tickets.append(
                {
                    "ticket_id": ticket_id,
                    "type": str(record.get("type") or "bug").strip(),
                    "title": record["title"].strip(),
                    "description": record["description"].strip(),
                    "category": category,
                    "subcategory": subcategory or None,
                    "root_cause": record["root_cause"].strip(),
                    "workaround": workaround or None,
                    "resolution": record["resolution"].strip(),
                    "created": str(record.get("created") or "").strip() or None,
                    "ticket_links": [u.strip() for u in ticket_links_raw],
                    "related_tickets": [r.strip() for r in related_raw],
                }
            )

    if not tickets and not errors:
        errors.append("tickets.jsonl contains zero tickets.")

    if errors:
        raise DataValidationError(errors)

    return tickets

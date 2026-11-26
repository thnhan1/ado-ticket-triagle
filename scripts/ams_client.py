#!/usr/bin/env python3
"""
Zero-dependency CLI helper for Agent / Copilot Skills to query the local AMS Knowledge Platform.
Works identically across Windows PowerShell, CMD, macOS, and Linux without curl quoting issues.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_BASE_URL = os.getenv("AMS_API_URL", "http://127.0.0.1:8000")


def request_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 15.0,
) -> Any:
    data_bytes = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data_bytes = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url=url, data=data_bytes, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        print(f"HTTP {exc.code} Error from {url}:\n{err_body}", file=sys.stderr)
        sys.exit(1)
    except urllib.error.URLError as exc:
        print(
            f"Connection failed ({exc.reason}) while calling {url}.\n"
            "Ensure the local AMS Knowledge Platform server is running:\n"
            "  .venv\\Scripts\\uvicorn app.main:app --host 127.0.0.1 --port 8000",
            file=sys.stderr,
        )
        sys.exit(2)


def cmd_health(base_url: str, _args: argparse.Namespace) -> None:
    res = request_json("GET", f"{base_url}/api/v1/health")
    print(json.dumps(res, indent=2))


def cmd_categories(base_url: str, args: argparse.Namespace) -> None:
    if args.id:
        safe_id = urllib.parse.quote(args.id.strip(), safe="")
        res = request_json("GET", f"{base_url}/api/v1/categories/{safe_id}")
    else:
        res = request_json("GET", f"{base_url}/api/v1/categories")
    print(json.dumps(res, indent=2))


def cmd_ticket(base_url: str, args: argparse.Namespace) -> None:
    safe_id = urllib.parse.quote(args.ticket_id.strip(), safe="")
    res = request_json("GET", f"{base_url}/api/v1/tickets/{safe_id}")
    print(json.dumps(res, indent=2))


def cmd_search(base_url: str, args: argparse.Namespace) -> None:
    queries: list[str] = args.query
    if len(queries) == 1:
        params: dict[str, Any] = {"q": queries[0], "limit": args.limit}
        if args.category:
            params["category"] = args.category
        qs = urllib.parse.urlencode(params)
        res = request_json("GET", f"{base_url}/api/v1/search?{qs}")
        print(json.dumps(res, indent=2))
        return

    # Multi-query expansion mode: aggregate and deduplicate across multiple query variants
    merged_by_id: dict[str, dict[str, Any]] = {}
    for q in queries:
        params = {"q": q, "limit": args.limit}
        if args.category:
            params["category"] = args.category
        qs = urllib.parse.urlencode(params)
        resp = request_json("GET", f"{base_url}/api/v1/search?{qs}")
        for item in resp.get("results", []):
            tid = item["ticket_id"]
            if tid not in merged_by_id:
                merged_by_id[tid] = {
                    **item,
                    "matched_queries": [q],
                    "aggregate_score": item["score"],
                }
            else:
                merged_by_id[tid]["matched_queries"].append(q)
                merged_by_id[tid]["aggregate_score"] = round(
                    merged_by_id[tid]["aggregate_score"] + item["score"], 6
                )

    ranked = sorted(
        merged_by_id.values(),
        key=lambda x: (-len(x["matched_queries"]), -x["aggregate_score"]),
    )[: args.limit]
    print(
        json.dumps(
            {
                "queries": queries,
                "category": args.category,
                "unique_count": len(ranked),
                "results": ranked,
            },
            indent=2,
        )
    )


def cmd_classify(base_url: str, args: argparse.Namespace) -> None:
    payload = {"title": args.title, "description": args.description}
    res = request_json("POST", f"{base_url}/api/v1/classify", payload=payload)
    print(json.dumps(res, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI client for AMS Knowledge Platform REST API.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Base API URL (default: http://127.0.0.1:8000)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_health = sub.add_parser("health", help="Check service status and loaded index")
    p_health.set_defaults(func=cmd_health)

    p_cats = sub.add_parser("categories", help="List categories or inspect a single category")
    p_cats.add_argument("--id", help="Optional category ID for detailed keywords & subcategories")
    p_cats.set_defaults(func=cmd_categories)

    p_ticket = sub.add_parser("ticket", help="Fetch full details of a historical ticket")
    p_ticket.add_argument("ticket_id", help="Ticket ID, e.g. AMS-1001")
    p_ticket.set_defaults(func=cmd_ticket)

    p_search = sub.add_parser("search", help="Run hybrid search (supports multiple --query flags)")
    p_search.add_argument("--query", "-q", action="append", required=True, help="Search query (repeatable)")
    p_search.add_argument("--limit", "-l", type=int, default=10, help="Max results (1-50)")
    p_search.add_argument("--category", "-c", default=None, help="Optional category filter")
    p_search.set_defaults(func=cmd_search)

    p_classify = sub.add_parser("classify", help="Classify an incoming ticket by title and description")
    p_classify.add_argument("--title", "-t", required=True, help="Ticket title")
    p_classify.add_argument("--description", "-d", required=True, help="Ticket symptom description")
    p_classify.set_defaults(func=cmd_classify)

    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    args.func(base, args)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Fetch one Product Hunt calendar day's posts through the official v2 API.

The token is read only from an environment variable and is never written to the
capture. One scheduled run may request several GraphQL pages so that the day's
inventory is complete.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


API_ENDPOINT = "https://api.producthunt.com/v2/api/graphql"
PH_TIMEZONE = ZoneInfo("America/Los_Angeles")
QUERY = """
query DailyPosts($first: Int!, $after: String, $postedAfter: DateTime!, $postedBefore: DateTime!) {
  posts(first: $first, after: $after, order: NEWEST, postedAfter: $postedAfter, postedBefore: $postedBefore) {
    totalCount
    pageInfo { hasNextPage endCursor }
    nodes {
      id name slug tagline description url website
      votesCount commentsCount reviewsCount reviewsRating
      createdAt featuredAt dailyRank
      thumbnail { type url videoUrl }
      media { type url videoUrl }
      topics { nodes { name slug } }
      productLinks { type url }
      makers { id name username headline }
      user { id name username headline }
    }
  }
}
""".strip()


def parse_day(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("date must be YYYY-MM-DD") from exc


def day_bounds(target: date) -> tuple[str, str]:
    start = datetime.combine(target, time.min, tzinfo=PH_TIMEZONE)
    end = start + timedelta(days=1)
    return start.isoformat(), end.isoformat()


def api_request(token: str, variables: dict) -> dict:
    payload = json.dumps({"query": QUERY, "variables": variables}).encode("utf-8")
    request = Request(
        API_ENDPOINT,
        data=payload,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=45) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise RuntimeError(f"Product Hunt API returned HTTP {exc.code}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach Product Hunt API: {exc.reason}") from exc
    if result.get("errors"):
        messages = "; ".join(str(item.get("message", "GraphQL error")) for item in result["errors"] if isinstance(item, dict))
        raise RuntimeError(f"Product Hunt API GraphQL error: {messages or 'unknown error'}")
    try:
        return result["data"]["posts"]
    except (KeyError, TypeError) as exc:
        raise RuntimeError("Product Hunt API response did not contain data.posts") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True, type=parse_day, help="Product Hunt calendar date (America/Los_Angeles)")
    parser.add_argument("--output", type=Path, required=True, help="Where to write api-capture.json")
    parser.add_argument("--token-env", default="PRODUCT_HUNT_TOKEN", help="Environment variable containing the bearer token")
    parser.add_argument("--page-size", type=int, default=50, choices=range(1, 101), metavar="1..100")
    parser.add_argument("--dry-run", action="store_true", help="Print date bounds and query metadata without calling the API")
    args = parser.parse_args()

    posted_after, posted_before = day_bounds(args.date)
    if args.dry_run:
        print(json.dumps({"date": args.date.isoformat(), "timezone": "America/Los_Angeles", "posted_after": posted_after, "posted_before": posted_before, "endpoint": API_ENDPOINT, "token_env": args.token_env}, ensure_ascii=False, indent=2))
        return 0

    token = os.environ.get(args.token_env, "").strip()
    if not token:
        print(
            f"FALLBACK_BROWSER: {args.token_env} is not configured; continue with the in-app browser route",
            file=sys.stderr,
        )
        return 3

    products: list[dict] = []
    cursor: str | None = None
    pages = 0
    total_count: int | None = None
    try:
        while True:
            response = api_request(token, {"first": args.page_size, "after": cursor, "postedAfter": posted_after, "postedBefore": posted_before})
            pages += 1
            nodes = response.get("nodes")
            page_info = response.get("pageInfo")
            if not isinstance(nodes, list) or not isinstance(page_info, dict):
                raise RuntimeError("Product Hunt API response has invalid nodes or pageInfo")
            products.extend(nodes)
            reported = response.get("totalCount")
            if isinstance(reported, int):
                total_count = reported
            if not page_info.get("hasNextPage"):
                break
            cursor = page_info.get("endCursor")
            if not isinstance(cursor, str) or not cursor:
                raise RuntimeError("Product Hunt API reported another page without an endCursor")
    except RuntimeError as exc:
        print(f"FALLBACK_BROWSER: API collection failed ({exc}); continue with the in-app browser route", file=sys.stderr)
        return 3

    now = datetime.now(PH_TIMEZONE)
    capture = {
        "schema_version": 1,
        "acquisition": "product_hunt_api_v2",
        "leaderboard_date": args.date.isoformat(),
        "day_timezone": "America/Los_Angeles",
        "accessed_at": now.isoformat(),
        "data_status": "in_progress" if args.date >= now.date() else "completed",
        "endpoint": API_ENDPOINT,
        "query_kind": "posts_by_created_at",
        "order": "NEWEST",
        "posted_after": posted_after,
        "posted_before": posted_before,
        "page_size": args.page_size,
        "page_count": pages,
        "pagination_complete": True,
        "total_count_reported": total_count,
        "products": products,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(capture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Fetched {len(products)} Product Hunt posts across {pages} page(s) into {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

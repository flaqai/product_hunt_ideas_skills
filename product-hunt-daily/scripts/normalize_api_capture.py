#!/usr/bin/env python3
"""Normalize a complete official Product Hunt API v2 capture into canonical JSON."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from export_contacts import validate


def canonical_url(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        return ""
    parts = urlsplit(value.strip())
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        return ""
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/") or "/", "", ""))


def profile_url(username: object) -> str:
    return f"https://www.producthunt.com/@{username}" if isinstance(username, str) and username else ""


def topic_rows(value: object) -> list[dict]:
    nodes = value.get("nodes", []) if isinstance(value, dict) else []
    result = []
    for node in nodes:
        if not isinstance(node, dict) or not node.get("name"):
            continue
        slug = str(node.get("slug") or "")
        result.append({"name": str(node["name"]), "slug": slug, "url": f"https://www.producthunt.com/topics/{slug}" if slug else ""})
    return result


def compact_media(value: object) -> list[dict]:
    result = []
    for item in value if isinstance(value, list) else []:
        if isinstance(item, dict):
            result.append({"type": item.get("type"), "url": item.get("url"), "videoUrl": item.get("videoUrl")})
    return result


def normalize(capture: object) -> tuple[dict | None, list[str]]:
    errors: list[str] = []
    if not isinstance(capture, dict):
        return None, ["root must be a JSON object"]
    required = {"acquisition", "leaderboard_date", "day_timezone", "accessed_at", "endpoint", "query_kind", "posted_after", "posted_before", "page_count", "pagination_complete", "products"}
    missing = sorted(required - set(capture))
    if missing:
        return None, ["root: missing keys: " + ", ".join(missing)]
    if capture["acquisition"] != "product_hunt_api_v2":
        errors.append("root.acquisition must be product_hunt_api_v2")
    if capture["day_timezone"] != "America/Los_Angeles":
        errors.append("root.day_timezone must be America/Los_Angeles")
    if capture["query_kind"] != "posts_by_created_at":
        errors.append("root.query_kind must be posts_by_created_at")
    if capture["pagination_complete"] is not True:
        errors.append("root.pagination_complete must be true")
    raw_products = capture["products"]
    if not isinstance(raw_products, list):
        errors.append("root.products must be an array")
        raw_products = []

    rows: list[dict] = []
    seen: set[str] = set()
    for position, post in enumerate(raw_products, 1):
        if not isinstance(post, dict):
            errors.append(f"products[{position}] must be an object")
            continue
        post_id = str(post.get("id") or "")
        slug = str(post.get("slug") or "")
        ph_url = canonical_url(post.get("url")) or (f"https://www.producthunt.com/posts/{slug}" if slug else "")
        identity = post_id or ph_url
        if not identity or identity in seen:
            errors.append(f"products[{position}] needs a unique id or Product Hunt URL")
            continue
        seen.add(identity)
        if not post.get("name"):
            errors.append(f"products[{position}] needs name")
            continue
        rows.append(dict(post, _ph_url=ph_url, _identity=identity))
    if errors:
        return None, errors

    # API order is NEWEST. A stable chronological export makes its generated rank
    # independent of page size while retaining API dailyRank in its own field.
    rows.sort(key=lambda item: (str(item.get("createdAt") or ""), item["_identity"]))
    products = []
    for rank, post in enumerate(rows, 1):
        daily_rank = post.get("dailyRank") if isinstance(post.get("dailyRank"), int) and post.get("dailyRank") > 0 else None
        makers = []
        for maker in post.get("makers", []) if isinstance(post.get("makers"), list) else []:
            if isinstance(maker, dict) and maker.get("name"):
                makers.append({"product_hunt_user_id": str(maker.get("id") or ""), "name": str(maker["name"]), "username": str(maker.get("username") or ""), "role": "Maker", "headline": str(maker.get("headline") or ""), "source_url": profile_url(maker.get("username")), "website_url": "", "x_url": ""})
        user = post.get("user") if isinstance(post.get("user"), dict) else {}
        website = canonical_url(post.get("website"))
        products.append({
            "rank": rank, "displayed_rank": rank, "api_daily_rank": daily_rank,
            "product_hunt_id": str(post.get("id") or ""), "slug": str(post.get("slug") or ""),
            "is_featured": daily_rank is not None, "featured_rank": daily_rank, "displayed_featured_rank": daily_rank,
            "featured_rank_source": "api_dailyRank" if daily_rank is not None else "",
            "observed_in_all": True, "observed_in_featured": daily_rank is not None, "recovered_from_view": "",
            "product_name": str(post.get("name") or ""), "tagline": str(post.get("tagline") or ""), "description": str(post.get("description") or ""),
            "upvotes": post.get("votesCount"), "comments": post.get("commentsCount"), "reviews_count": post.get("reviewsCount"), "reviews_rating": post.get("reviewsRating"),
            "created_at": str(post.get("createdAt") or ""), "featured_at": str(post.get("featuredAt") or ""),
            "product_hunt_url": post["_ph_url"], "product_hunt_visit_url": website, "official_website_url": website,
            "thumbnail": post.get("thumbnail"), "media": compact_media(post.get("media")), "topics": topic_rows(post.get("topics")),
            "product_links": post.get("productLinks") if isinstance(post.get("productLinks"), list) else [], "developers": makers,
            "submitter": {"name": str(user.get("name") or ""), "role": "Submitter", "source_url": profile_url(user.get("username"))},
            "company": {"name": "", "source_url": "", "confidence": ""}, "enrichment_status": "not_started", "contact_status": "not_checked", "contact_form_url": "", "last_verified_at": "",
            "emails": [], "public_channels": [], "pages_checked": [], "notes": "Official API inventory. website is the API website field; resolve/verify it in the in-app browser before contact enrichment.",
        })

    featured = sum(product["is_featured"] for product in products)
    data = {
        "schema_version": 2, "leaderboard_date": capture["leaderboard_date"], "day_timezone": capture["day_timezone"],
        "leaderboard_url": f"https://www.producthunt.com/leaderboard/daily/{capture['leaderboard_date'].replace('-', '/')}",
        "inventory_source": "product_hunt_api_v2", "inventory_source_url": capture["endpoint"], "inventory_source_tier": "official_api", "accessed_at": capture["accessed_at"],
        "data_status": capture.get("data_status", "completed"), "collection_scope": "api_posts_by_created_at", "sort_order": "api_created_at_ascending", "inventory_complete": True,
        "api_collection": {"endpoint": capture["endpoint"], "query_kind": capture["query_kind"], "posted_after": capture["posted_after"], "posted_before": capture["posted_before"], "page_count": capture["page_count"], "pagination_complete": True, "total_count_reported": capture.get("total_count_reported")},
        "source_row_count": len(raw_products), "duplicate_row_count": 0, "expected_product_count": len(products), "extracted_product_count": len(products),
        "expected_featured_count": featured, "extracted_featured_count": featured, "expected_unfeatured_count": len(products) - featured, "extracted_unfeatured_count": len(products) - featured, "products": products,
    }
    return (data, validate(data))


def render_markdown(data: dict) -> str:
    lines = [
        f"# Product Hunt API inventory: {data['leaderboard_date']}", "",
        f"- Product Hunt timezone: {data['day_timezone']}",
        f"- Query: posts created within the calendar-day bounds", 
        f"- Products: {data['extracted_product_count']}",
        f"- Posts with API dailyRank: {data['extracted_featured_count']}",
        f"- API pages: {data['api_collection']['page_count']}",
        f"- Accessed at: {data['accessed_at']}", "",
        "| Chronological | Daily rank | Product | Makers | Votes | Comments | Website |",
        "|---:|---:|---|---|---:|---:|---|",
    ]
    for product in data["products"]:
        name = product["product_name"].replace("|", "\\|")
        makers = ", ".join(item.get("name", "") for item in product["developers"]).replace("|", "\\|")
        website = product["official_website_url"]
        website_cell = f"[Visit]({website})" if website else "—"
        lines.append(f"| {product['rank']} | {product.get('api_daily_rank') or '—'} | [{name}]({product['product_hunt_url']}) | {makers or '—'} | {product['upvotes'] if product['upvotes'] is not None else '—'} | {product['comments'] if product['comments'] is not None else '—'} | {website_cell} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_capture", type=Path)
    parser.add_argument("output_json", type=Path)
    parser.add_argument("--markdown", type=Path, help="Optional readable all-products Markdown output")
    args = parser.parse_args()
    try:
        capture = json.loads(args.input_capture.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: unable to read API capture: {exc}", file=sys.stderr)
        return 2
    data, errors = normalize(capture)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(render_markdown(data), encoding="utf-8")
    print(f"Normalized {data['extracted_product_count']} complete API products ({data['extracted_featured_count']} with dailyRank)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

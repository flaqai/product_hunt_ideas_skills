#!/usr/bin/env python3
"""Select the Product Hunt acquisition route without exposing API credentials."""

from __future__ import annotations

import argparse
import json
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


PH_TIMEZONE = ZoneInfo("America/Los_Angeles")


def resolve_date(value: str) -> date:
    today = datetime.now(PH_TIMEZONE).date()
    if value == "today":
        return today
    if value == "yesterday":
        return today - timedelta(days=1)
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("date must be today, yesterday, or YYYY-MM-DD") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default="yesterday", type=resolve_date)
    parser.add_argument("--token-env", default="PRODUCT_HUNT_TOKEN")
    args = parser.parse_args()

    token_configured = bool(os.environ.get(args.token_env, "").strip())
    result = {
        "leaderboard_date": args.date.isoformat(),
        "day_timezone": "America/Los_Angeles",
        "route": "official_api" if token_configured else "in_app_browser",
        "reason": "api_token_configured" if token_configured else "api_token_not_configured",
        "token_env": args.token_env,
        "token_configured": token_configured,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

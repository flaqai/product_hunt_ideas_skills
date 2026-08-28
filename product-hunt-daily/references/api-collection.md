# Official Product Hunt API collection

Use this route when the user wants a scheduled, reproducible daily inventory and `PRODUCT_HUNT_TOKEN` is already configured. The API is an official GraphQL v2 endpoint, but it is **not anonymous**: it requires `Authorization: Bearer …`. Read Product Hunt's current API documentation and terms before use; do not commit, print, or place the token in capture files.

In automatic mode, run `scripts/select_collection_route.py` first. A missing token is not an error: start the in-app-browser workflow immediately. `fetch_product_hunt_api.py` uses exit code `3` for a sanitized missing-token, authentication, rate-limit, network, or GraphQL failure that should trigger the same browser fallback. Never include the token value in the fallback note.

## What this route collects

The daily query uses `posts` with `postedAfter`, `postedBefore`, `order: NEWEST`, and cursor pagination. The time window is an exact Product Hunt calendar day in `America/Los_Angeles`:

- start: `YYYY-MM-DDT00:00:00` in Los Angeles;
- end: the following midnight, exclusive;
- one scheduled run should paginate until `hasNextPage` is false.

The API capture preserves Product Hunt post identifiers/URLs, text, metrics, `website`, product links, media, topics, makers, submitter, timestamps, and `dailyRank` when the API provides it. `website` is the official API's website/redirect field. Treat it as the official website candidate; open it in the Codex in-app browser before claiming its final resolved destination or researching contacts.

This is a **posts-created-on-that-day** inventory. It is not a substitute for the browser's visible All/Featured view: API `dailyRank` can be absent and a later-changing leaderboard/UI view can differ. Use the browser workflow when the requested result specifically requires visible ranks, All/Featured reconciliation, every page's rendered detail, or contact enrichment.

## Daily API run

Set the token only in the current shell/session, then run once after the previous Los Angeles day has ended (for example, shortly after 00:15 Los Angeles time):

```bash
export PRODUCT_HUNT_TOKEN='your-token-in-the-current-session-only'
python3 scripts/fetch_product_hunt_api.py \
  --date 2026-08-24 \
  --output output/product-hunt-daily-2026-08-24/api-capture.json
python3 scripts/normalize_api_capture.py \
  output/product-hunt-daily-2026-08-24/api-capture.json \
  output/product-hunt-daily-2026-08-24/contacts.json \
  --markdown output/product-hunt-daily-2026-08-24/all-products.md
python3 scripts/export_contacts.py \
  output/product-hunt-daily-2026-08-24/contacts.json \
  output/product-hunt-daily-2026-08-24/contacts.csv
python3 scripts/audit_contacts.py \
  output/product-hunt-daily-2026-08-24/contacts.json \
  output/product-hunt-daily-2026-08-24/contact-audit.md
python3 scripts/write_sources.py \
  output/product-hunt-daily-2026-08-24/contacts.json \
  output/product-hunt-daily-2026-08-24/sources.md
```

`fetch_product_hunt_api.py --dry-run --date YYYY-MM-DD --output ignored.json` verifies the Los Angeles date bounds without reading a token or making a network request.

Automatic preflight:

```bash
python3 scripts/select_collection_route.py --date yesterday
```

Use `--date today` for “today/latest” requests and an explicit ISO date for historical collection. The selector always exits successfully for a valid date because both `official_api` and `in_app_browser` are supported routes.

## Publication boundary

An API example publishes `api-capture.json` as its raw capture, while a browser example publishes `browser-capture.json`. Both must pass the canonical validation and include every standard final artifact before `update_example_index.py` will index them. Do not describe API chronology as a visible Product Hunt leaderboard rank; retain `api_daily_rank` separately when present.

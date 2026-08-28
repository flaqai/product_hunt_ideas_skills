---
name: product-hunt-daily
description: "Collect a Product Hunt daily inventory with automatic API-to-browser fallback: use the official v2 API when a token is configured, otherwise continue through the Codex in-app browser; normalize, validate, export, and audit JSON/CSV. Use for latest or scheduled daily product lists, dated product research, maker/team discovery, public company contact research, lead lists, rankings, and Chinese Product Hunt reports."
---

# Product Hunt Daily

Use automatic route selection unless the user explicitly chooses a source:

- **Official API route:** for a scheduled, complete inventory of posts created on a Product Hunt calendar day. It requires a user-authorized Product Hunt bearer token kept only in an environment variable. Use the bundled API script; never expose or save the token.
- **In-app browser route:** for Product Hunt's visible All/Featured views, rendered-page evidence, final website resolution, and public contact enrichment. Do not substitute `web` search, a standalone browser, or an unofficial feed.

Missing API configuration is a routing decision, not a blocker. If the token is absent, rejected, rate-limited, or the API is unavailable, immediately continue with the in-app browser route and record the fallback reason. Do not ask the user to configure a token before trying the browser.

The two routes have different semantics. An API date window is not proof of a rendered All/Featured leaderboard position. Preserve the selected source and do not silently merge facts from different routes.

## Required references

- Read `references/browser-collection.md` before using the browser route.
- Read `references/api-collection.md` before using the official API route.
- Read `references/contact-enrichment-schema.md` before building the capture JSON.
- Read `references/contact-enrichment-playbook.md` before visiting official websites or collecting contacts.
- Read `references/wechat-markdown-template.md` only when writing a WeChat article.

## Automatic route selection

1. Resolve the requested date first: “today/latest” means the current Product Hunt date in `America/Los_Angeles`; a scheduled daily archive normally means the completed previous day.
2. Run `python3 scripts/select_collection_route.py --date today|yesterday|YYYY-MM-DD`. It checks only whether `PRODUCT_HUNT_TOKEN` is configured and never prints its value.
3. When the result is `official_api`, attempt the API workflow. Treat exit code `3` from `fetch_product_hunt_api.py` as an instruction to continue immediately with the browser workflow, not as task failure.
4. When the result is `in_app_browser`, skip the API request and start the browser workflow directly. Record `api_token_not_configured` as the fallback reason in the raw capture or handoff.
5. Only stop after the selected browser route reaches a genuine browser blocker and its bounded recovery in `browser-collection.md` also fails. Preserve partial observations instead of retrying indefinitely.

## Browser collection workflow

1. Select the in-app browser exactly as required by the installed Browser skill and read its complete documentation before interaction. Keep research tabs in the background.
2. Resolve “today” to the current Product Hunt calendar date in `America/Los_Angeles`. State the exact date because it can differ from the user's timezone.
3. Open `https://www.producthunt.com/leaderboard/daily/YYYY/M/D` using the bounded navigation recovery in `browser-collection.md`. Inspect a fresh DOM snapshot before locating controls; never rely on memorized CSS classes.
4. Confirm the `All` destination from visible UI, then click it or navigate directly to that confirmed URL in the same browser. Collect virtualized cards in scroll segments until two consecutive end checks add no new canonical Product Hunt URLs and the page is visibly at its end. Record printed rank numbers and sort by them; do not trust DOM order.
5. Select `Featured`, repeat the end checks, and record its visible order. Merge Featured membership into the All inventory by canonical Product Hunt URL. Never drop non-Featured products. If two verified official passes show a numbered Featured product absent from All, explicitly enable the documented official-view union recovery; preserve both views and never treat an unnumbered promoted card as a product.
6. Open every All product page in a bounded set of reusable tabs. For each launch, collect the visible name, tagline, description, votes, comments, reviews if shown, topics, media URLs, Product Hunt URL, official Visit URL, launch timestamp/status, all displayed Makers, and the separately labeled submitter/hunter when visible.
7. If the requested scope includes company or contact data, follow the official Visit destination in the same in-app browser and run the public-contact workflow. Do not submit forms, log in, or transmit data.
8. Save the browser observations in `browser-capture.json` using the schema reference. Normalize and validate them:

   ```bash
   python3 scripts/normalize_browser_capture.py browser-capture.json contacts.json --markdown all-products.md
   python3 scripts/export_contacts.py contacts.json contacts.csv
   python3 scripts/audit_contacts.py contacts.json contact-audit.md
   python3 scripts/write_sources.py contacts.json sources.md
   ```

9. Fix any validation error rather than weakening the completeness marker. Finalize browser tabs after extraction, retaining none unless the user explicitly needs a live page.

## API daily collection workflow

1. Read `references/api-collection.md`. Use the API only when route selection reports that the token environment variable is configured; do not ask the user to paste it into chat or store it in the repository.
2. Resolve “previous day” in `America/Los_Angeles`, and schedule/run only after that day closes. The bundled script paginates within one daily run.
3. Run `fetch_product_hunt_api.py` to create `api-capture.json`. On exit code `3`, record the sanitized error and continue with the browser workflow. On success, run `normalize_api_capture.py` to create `contacts.json` and `all-products.md`.
4. Run the existing CSV, audit, and sources scripts. API-only inventories begin with contact enrichment as `not_started`; use the in-app browser workflow before adding website/contact claims.
5. If a request needs visible ranking or complete Launch Team detail, use the browser workflow as a separately evidenced follow-up rather than relabeling API fields as browser observations.

## Completeness rules

Call the inventory complete only when all conditions hold:

- All view reached a visible end and two consecutive saved URL arrays produced the same unique set.
- Every All row has a canonical Product Hunt URL and unique position.
- Featured view reached a visible end and its URLs are a subset of All, or a persistent official-view discrepancy is explicitly preserved by the guarded union recovery.
- Any displayed All/Featured total matches the extracted unique count.
- Every All product page was opened, has a matching detail record, and records that description, metrics, Topics, media, team, and Visit sections were checked.
- The second final All-view pass produces the same URL set as the first final pass.

For a live Product Hunt date, use `data_status: in_progress` even when the current browser snapshot reconciles. State that new products, ordering, votes, comments, and Featured decisions can still change. Use `partial` and explain the gap when sign-in, CAPTCHA, rate limiting, rendering failure, missing cards, or a count mismatch blocks completion.

## Team and contact rules

Treat Product Hunt Makers as the launch-team starting point, not the full company org chart. Keep Maker, submitter/hunter, founder, employee, advisor, and repository contributor roles distinct.

Collect only intentionally public professional contact information from visible webpages: company identity, business email, contact or booking form, labeled business phone, and official GitHub, LinkedIn, X, Discord, app-store, or other linked profiles. Preserve the exact visible source URL and a short evidence note.

Never guess email patterns, inspect hidden application state, mine Git commits or WHOIS personal data, bypass login/CAPTCHA/robots/paywalls, use leaked or brokered data, or send test messages. Keep security contacts classified as security-only.

## Deliverables

Create only the requested artifacts under `product-hunt-daily-YYYY-MM-DD/`:

```text
browser-capture.json   raw structured observations from visible browser pages (browser route)
api-capture.json       raw official GraphQL response data without a token (API route)
contacts.json          canonical complete inventory and nested evidence
all-products.md        readable full list
contacts.csv           detailed product/contact export
contact-audit.md       contact evidence coverage and research gaps
sources.md             Product Hunt and official-site evidence ledger
article.md             optional report
```

In the handoff, state the Product Hunt date/timezone, live/completed status, All and Featured counts, both end checks, detail-page coverage, contact scope, inaccessible pages, and output paths.

For a local run, write under `product-hunt-daily/output/product-hunt-daily-YYYY-MM-DD/`. When the user explicitly asks to publish a validated run as an open-source project example, copy the final artifacts to the repository-level `examples/YYYY-MM-DD/`, add a concise date-level `README.md`, then run `python3 product-hunt-daily/scripts/update_example_index.py`. This command strictly validates every dated `contacts.json` and rebuilds `examples/index.json`, `examples/README.md`, and the repository README date table. Never publish partial or unvalidated captures as completed examples.

Use Simplified Chinese for the repository's default `README.md`. Keep the full English landing page in `README.en.md` and shorter localized entry points under the repository-level `i18n/`. When publishing new example dates, keep translated landing pages linked to the shared validated example index instead of duplicating daily data into every language.

## QA

- Confirm `inventory_source` matches the selected route. For API, require a complete cursor pagination record and exact Los Angeles date bounds; for browser, require URL-set/count reconciliation for All and Featured and complete detail-page coverage.
- Confirm a missing or failed API did not terminate the task before the browser fallback was attempted.
- Confirm browser `rank` is the All-view position and `featured_rank` is only the Featured-view position. For API, `rank` is chronological export order and `api_daily_rank` is retained separately when supplied.
- Confirm every Maker/profile and every contact fact has a visible source URL.
- Confirm inventory-only contact rows remain `not_started`/`not_checked`.
- Confirm JSON normalization, CSV export, audit, and source-ledger scripts all exit successfully.
- Confirm the written report distinguishes a live browser snapshot from a frozen day-end result.

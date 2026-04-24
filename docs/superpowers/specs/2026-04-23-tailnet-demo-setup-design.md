# Tailnet Demo Setup — Design

**Date:** 2026-04-23
**Demo date:** 2026-04-24
**Audience:** Ray's manager + Materials Selection & Acquisition Manager (both familiar with Datasette)
**Goal:** Run `datasette-suggest-purchase` on `ray-desktop-ts` so it is reachable over the tailnet at an HTTPS URL, seeded with realistic demo data, with a tight ~5-minute walkthrough.

---

## Part 1 — Deployment on tailnet

**Topology.** Datasette and the fake Sierra API run natively on `ray-desktop-ts` (this host) via the existing `scripts/dev.sh`. Tailscale reverse-proxies the app over HTTPS to the tailnet only.

**Bindings.**
- Datasette listens on `127.0.0.1:8001` (default, unchanged).
- Fake Sierra listens on `127.0.0.1:9009` (default, unchanged).
- `tailscale serve https / http://127.0.0.1:8001` proxies the public tailnet hostname to Datasette.

**Public URL.** `https://ray-desktop-ts.tail32b82.ts.net/`

- Cert is auto-issued by Tailscale.
- Only devices on Ray's tailnet can resolve or reach this hostname.

**Config changes to `datasette.yaml`.**

| Setting | Value | Reason |
| --- | --- | --- |
| `enforce_https` | `false` | Tailscale terminates TLS; the app sees plain HTTP on localhost. Flipping this would reject every request. |
| `cookie_secure` | `true` | Public transport is HTTPS, so mark session cookies `Secure` — matches how we'd run in prod. |

**Verification gate.** Before declaring the deployment ready, log in from another tailnet device (laptop or tablet) at the public URL, submit a request end-to-end, and confirm the session cookie survives navigation. If cookies fail (e.g. due to `Secure` + proxied HTTP header mismatch), fall back to `cookie_secure: false` and note it in `DEMO.md`.

---

## Part 2 — Demo data seeding

### Seeded requests

A new script `scripts/seed_demo_data.py` inserts **5 curated purchase requests** from one test patron (the existing `12345678901234 / 1234`). Each request is picked to showcase a different bot capability, giving the selection manager a tour of what automation is already doing:

1. **Clean ISBN, not owned** — real recent title with a valid ISBN pasted in. Bot extracts the ISBN, catalog says `none`, Open Library enriches with authoritative title/author/publish year. **Demo beat:** "It already pulled the real metadata — the selector doesn't have to look this up."
2. **Messy free-text, no identifier** — something like "that new book about AI by the Google guy, blue cover". Bot extracts nothing useful, catalog match is `none`, no Open Library enrichment (no ISBN + PII gate off for safety). **Demo beat:** "Today this still falls to staff — but M4 adds LLM-assisted refinement that will fix exactly this case." Honest teaser, not a rough edge hidden.
3. **Already-owned ISBN** — ISBN that exists in the seeded fake-Sierra catalog. Bot returns `catalog_match: exact` with holdings info. **Demo beat:** "Duplicate detected — saves the selector from ordering something we already have."
4. **DOI / article request** — patron pastes a DOI for a journal article. Bot extracts the DOI and records it in the evidence packet. **Demo beat:** "It handles scholarly material too, not just books."
5. **Publisher / Amazon URL paste** — patron pastes a URL containing an ISBN in the path. Bot extracts the ISBN from the URL, catalog says `none`, Open Library enriches. **Demo beat:** "Even when the patron pastes a link instead of typing, it finds the right book."

### Fake Sierra catalog changes

`scripts/fake_sierra.py` needs a known-owned ISBN so request #3's duplicate detection actually fires. Add **one known-owned title** (real ISBN, plausible title/author, a couple of item records with locations/statuses) to the fake catalog's in-memory fixtures. Keep the rest of fake Sierra as-is.

### Bot processing

After seeding, run the bot once (`python -m suggest_a_bot --db suggest_purchase.db --once`) so all 5 requests have `bot_status=completed` with evidence packets, catalog results, and Open Library enrichment populated **before the demo starts**. The staff view will open with data already in place — no "watch me wait for the bot" moment on stage.

---

## Part 3 — Demo script + preflight

### `scripts/demo-preflight.sh`

One command, idempotent, gets the host from cold-start to demo-ready:

1. Delete and re-create `suggest_purchase.db` (clean state, no leftover test requests).
2. Run `scripts/init_db.py` to apply all migrations.
3. Run `scripts/seed_demo_data.py` to insert the 5 curated requests.
4. Start fake Sierra in the background (if not already running).
5. Start Datasette in the background on `127.0.0.1:8001` (if not already running).
6. Run `python -m suggest_a_bot --db suggest_purchase.db --once` to enrich all seeded requests.
7. Run `tailscale serve https / http://127.0.0.1:8001` (idempotent; no-op if already serving).
8. Print:
   - Public URL: `https://ray-desktop-ts.tail32b82.ts.net/`
   - Patron credentials: `12345678901234 / 1234`
   - Staff credentials: `admin / <STAFF_ADMIN_PASSWORD from env>`
   - The 5 seeded request IDs, in walkthrough order.

The script exits clean once everything is up. A sibling `scripts/demo-teardown.sh` stops fake Sierra, stops Datasette, and runs `tailscale serve reset`.

### `docs/DEMO.md`

A short runbook containing:

- Public URL + credentials (same as preflight output).
- The walkthrough script (below).
- "If something breaks" fallbacks.

### Walkthrough script (~5 minutes)

1. **Patron view — 60s.** Open the public URL on the laptop. Log in as the test patron. Submit a new free-text request live ("just so you can see what the patron sees"). Land on confirmation. Click "My Requests", show the new one + the 5 seeded ones with their statuses.
2. **Staff view — 3 min.** Log out as patron, log in as staff. Open the `purchase_requests` Datasette table — the audience already knows Datasette, so lean into it rather than apologize. Filter to `bot_status = completed`. Open each of the 5 seeded requests in turn and narrate the "demo beat" (above) for each. Use request #3 (duplicate detection) and request #1 (Open Library enrichment) as the two big moments. Update one request's status to `in_review` live to show the audit trail.
3. **Close — 60s.** Show the `request_events` table — every state change, every bot run, every login is audited. Mention what's next: M4 input refinement (which solves request #2's gap), consortium check, selection-guidance LLM.

### "If something breaks" fallbacks

- **Tailnet URL won't load from laptop:** fall back to the host's own Firefox at `http://127.0.0.1:8001` — tailnet was a delivery convenience, not the feature.
- **Bot enrichment looks empty:** re-run the bot one-shot from a second terminal; refresh the page.
- **Sierra auth fails:** `scripts/dev.sh` restarts both fake Sierra and Datasette fresh.

---

## Out of scope

- Real Sierra integration (fake Sierra is correct for this audience and this demo).
- M4 input refinement (not implemented yet; acknowledged explicitly in request #2's demo beat).
- CI/CD, production deployment, staff RBAC beyond admin, TLS on fake Sierra.
- Any code change to the plugin itself — this is a deployment + seeding + demo-prep task.

## Files touched

**New:**
- `scripts/seed_demo_data.py` — inserts the 5 curated requests.
- `scripts/demo-preflight.sh` — one-command demo bring-up.
- `scripts/demo-teardown.sh` — clean shutdown.
- `docs/DEMO.md` — runbook.

**Modified:**
- `datasette.yaml` — flip `cookie_secure: true`.
- `scripts/fake_sierra.py` — add one known-owned ISBN to the catalog fixtures.

**Unchanged:** all plugin source (`src/datasette_suggest_purchase/`, `src/suggest_a_bot/`) and existing tests.

# Resume Prompt — Tailnet Demo Setup (paused 2026-04-23)

Paste everything below this line as the first message in a fresh Claude Code session.

---

I'm resuming work on the tailnet demo setup for `datasette-suggest-purchase`.
Demo is for my manager + the Materials Selection & Acquisition Manager.

## Design docs to read first

- **Spec:** `docs/superpowers/specs/2026-04-23-tailnet-demo-setup-design.md`
- **Plan:** `docs/superpowers/plans/2026-04-23-tailnet-demo-setup.md`
- **This file:** `docs/superpowers/2026-04-23-resume-prompt.md`

## What's already done (committed on branch `security-remediation-sprints`)

1. `datasette.yaml` has `cookie_secure: true` + `enforce_https: false` for Tailscale-fronted HTTPS.
2. `scripts/seed_demo_data.py` + `tests/unit/test_seed_demo_data.py` seed 5 curated demo requests for patron `100001`. 4 pytest tests pass; full suite at 339 passing.
3. I manually brought the stack up on the tailnet at `https://ray-desktop-ts.tail32b82.ts.net/` and confirmed it responds 200 over HTTPS. The preflight, teardown, and runbook scripts from the plan are **not yet written** — that was the trade for fast-tracking to a running server.

## Known bug discovered, NOT yet fixed (demo-breaking for request #5)

In `src/suggest_a_bot/pipeline.py:385`, the bot calls `scrub_pii(isbn)` before the Open Library ISBN lookup. The PII regex `\b\d{12,16}\b` in `src/suggest_a_bot/openlibrary.py:31` (intended for credit-card numbers) also matches every ISBN-13, so ISBNs get redacted and the whole ISBN→edition enrichment path silently falls through to a title-search fallback.

**Fix:** in `pipeline.py:385`, remove the `isbn = scrub_pii(isbn)` line (ISBNs are identifiers, already validated at evidence extraction; they are not PII). Keep `scrub_pii(title)` and `scrub_pii(author)` — those are user-provided free text.

**Regression test:** add a test in `tests/unit/test_pii_scrubber.py` (or a new `test_openlibrary_stage_pii.py`) confirming a 13-digit ISBN round-trips through the enrichment stage unscrubbed. Mock the HTTP client; assert the URL hit is `/isbn/9780063250833.json`, not `/isbn/[redacted].json`.

This is the **top priority** next task. Without it, the demo's request #5 enriches with the wrong book.

## TODO in priority order

1. **ISBN PII-scrub bug** — the `src/suggest_a_bot/pipeline.py:385` fix above. ~2 line change + regression test. Then re-run the seed+bot smoke test in the plan's Task 4 and verify request #5 lands on "James" by Percival Everett (ISBN 9780593686867) with `match_confidence: high` and `source_query: isbn:9780593686867` in `openlibrary_enrichment_json`.
2. **Task 5 from the plan — `scripts/demo-preflight.sh`** — one-command bring-up. Plan has the full script body. Key real-world detail I found while bringing the stack up manually: this machine's `.venv/bin/datasette` has a stale shebang pointing at `/home/ray/dev/datasette-sierra-suggest-purchase/.venv/bin/python` (old checkout path), so the preflight script must invoke Datasette via `.venv/bin/python -m datasette ...`, NOT `.venv/bin/datasette ...`. Also: `tailscale serve --bg 8001` (simpler modern syntax) is what works on this host, not the `https / http://127.0.0.1:8001` form in the plan. Update the plan's preflight script accordingly.
3. **Task 6 — `scripts/demo-teardown.sh`**. Kills `fake_sierra.py`, datasette, and runs `tailscale serve reset`.
4. **Task 7 — `docs/DEMO.md`** runbook. Full content already in the plan; just write it out.
5. **Task 8 — cross-device rehearsal**. I do this manually from laptop/tablet on the tailnet.

## How to check the current state when you start

```bash
# Is anything still running?
lsof -iTCP:8001 -sTCP:LISTEN 2>/dev/null
lsof -iTCP:9009 -sTCP:LISTEN 2>/dev/null
tailscale serve status

# Demo data still in place?
.venv/bin/python -c "import sqlite3; c=sqlite3.connect('suggest_purchase.db'); \
  [print(r) for r in c.execute('SELECT request_id, bot_status, catalog_match FROM purchase_requests ORDER BY created_ts')]"

# Tests green?
.venv/bin/pytest tests/ -q
```

If the stack isn't running, don't re-bring-it-up by hand — that's what task #2 (the preflight script) is for. Fix the bug first, then write the preflight, then use it.

## Don't get distracted

- We're on branch `security-remediation-sprints`. Every task commits independently. Don't batch.
- Don't modify `scripts/fake_sierra.py` — the `9780312577230 → "The Women"` mapping it already contains is what request #3's duplicate-detection demo relies on.
- Don't rewrite the seed script's `raw_query` strings — they're referenced in the runbook and in the bot's evidence extraction expectations.
- The scrub-bug fix is a legitimate bug fix, not scope creep — every production bot run is silently crippled by it right now.

Start by reading the spec and plan, then execute in the TODO order above.

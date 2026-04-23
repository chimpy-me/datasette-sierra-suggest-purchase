# Tailnet Demo Setup — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deploy `datasette-suggest-purchase` on `ray-desktop-ts` reachable over the tailnet via HTTPS, seed five curated demo requests, and provide a one-command preflight plus a walkthrough runbook for a ~5-minute stakeholder demo on 2026-04-24.

**Architecture:** Run the existing native stack (`scripts/dev.sh` → fake Sierra + Datasette on localhost). Front it with `tailscale serve https / http://127.0.0.1:8001` so the service is reachable at `https://ray-desktop-ts.tail32b82.ts.net/` with an auto-issued Tailscale cert. Seed a curated DB so the staff view opens onto pre-enriched bot output. No plugin source code changes.

**Tech Stack:** Bash, Python (sqlite3 + suggest-a-bot CLI), Datasette, Tailscale, pytest.

**Spec:** `docs/superpowers/specs/2026-04-23-tailnet-demo-setup-design.md`

---

## File Structure

**New files:**

| Path | Responsibility |
| --- | --- |
| `scripts/seed_demo_data.py` | Python script that inserts 5 curated `purchase_requests` rows plus matching `submitted` events for the test patron. |
| `scripts/demo-preflight.sh` | One-command bash script: reset DB, seed, start fake Sierra + Datasette, run bot once, start `tailscale serve`, print creds/URLs. |
| `scripts/demo-teardown.sh` | Stop Datasette, fake Sierra, and `tailscale serve reset`. |
| `docs/DEMO.md` | Runbook: URL, creds, walkthrough script, fallbacks. |
| `tests/unit/test_seed_demo_data.py` | Pytest for the seed script — verifies 5 rows, correct patron, matching events. |

**Modified files:**

| Path | Change |
| --- | --- |
| `datasette.yaml` | Add `cookie_secure: true` and `enforce_https: false` to plugin config block. |

**Unchanged:** all of `src/`, `scripts/dev.sh`, `scripts/fake_sierra.py` (its existing catalog already contains an ISBN we will reuse for the duplicate-detection demo), the existing database/migrations.

---

## Demo Data — Fixed Values

Five requests, all submitted by patron `100001` (barcode `12345678901234`). These values are referenced by the seed script and the demo runbook — use them exactly.

| # | Format | `raw_query` | Expected bot result |
| --- | --- | --- | --- |
| 1 | `book` | `Yellowface by R.F. Kuang — ISBN 9780063250833. Saw a great review.` | Evidence: ISBN `9780063250833`. Catalog: `none`. Open Library: enriched. |
| 2 | `book` | `looking for that new book about AI by the guy from Google — blue cover. I think it came out last year?` | Evidence: empty. Catalog: `none`. Open Library: not run (no ISBN, PII-safe). |
| 3 | `book` | `The Women by Kristin Hannah — ISBN 9780312577230` | Evidence: ISBN `9780312577230`. Catalog: `exact` (fake Sierra `b1000001`). Open Library: skipped (already owned). |
| 4 | `any`  | `Please acquire: https://doi.org/10.1038/s41586-023-06619-y — for the environmental science collection.` | Evidence: DOI `10.1038/s41586-023-06619-y`. Catalog: `none`. Open Library: not run (DOI, not ISBN). |
| 5 | `ebook` | `https://www.amazon.com/dp/9780385550932` | Evidence: ISBN `9780385550932` (from URL). Catalog: `none`. Open Library: enriched (James by Percival Everett). |

Request #3's ISBN `9780312577230` matches `b1000001` ("The Women: A Novel") in `scripts/fake_sierra.py`, so duplicate detection fires without any changes to fake Sierra.

---

## Task 1: Flip cookie_secure in datasette.yaml

**Files:**
- Modify: `datasette.yaml` (end of the `datasette-suggest-purchase:` plugin block, before `rules:`)

- [ ] **Step 1: Read current datasette.yaml**

Run: `cat datasette.yaml`
Expected: plugin block ends with `rule_mode: "report"` followed by `rules:` section.

- [ ] **Step 2: Add cookie/HTTPS settings**

Edit `datasette.yaml`. In the `datasette-suggest-purchase:` block, insert the two new keys between `rule_mode: "report"` and `rules:` so the block reads:

```yaml
    # Rule mode: "report" (log violations) or "enforce" (block submissions)
    # POC uses "report" - violations are recorded but don't block
    rule_mode: "report"

    # HTTPS/cookie posture for tailnet demo (Tailscale terminates TLS).
    cookie_secure: true
    enforce_https: false

    # Rules configuration (POC minimal - just rate limit)
    rules:
```

- [ ] **Step 3: Verify YAML parses**

Run: `uv run python -c "import yaml; yaml.safe_load(open('datasette.yaml'))"`
Expected: no output, exit 0. Any parse error means fix indentation.

- [ ] **Step 4: Run the existing plugin config tests**

Run: `.venv/bin/pytest tests/unit/test_config_loading.py -v`
Expected: all tests PASS. (The existing config-loading tests exercise whatever keys are present.)

- [ ] **Step 5: Commit**

```bash
git add datasette.yaml
git commit -m "chore: enable cookie_secure for tailnet HTTPS demo"
```

---

## Task 2: Write the seed script — failing test

**Files:**
- Create: `tests/unit/test_seed_demo_data.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_seed_demo_data.py`:

```python
"""Tests for scripts/seed_demo_data.py."""

import sqlite3
from pathlib import Path

from datasette_suggest_purchase.migrations import run_migrations


def _fresh_db(tmp_path: Path) -> Path:
    db = tmp_path / "seed_test.db"
    run_migrations(db)
    return db


def test_seed_inserts_five_requests_for_test_patron(tmp_path: Path) -> None:
    from scripts import seed_demo_data

    db = _fresh_db(tmp_path)
    seed_demo_data.seed(db)

    conn = sqlite3.connect(db)
    try:
        rows = conn.execute(
            "SELECT patron_record_id, status, bot_status FROM purchase_requests"
        ).fetchall()
    finally:
        conn.close()

    assert len(rows) == 5
    assert all(row[0] == 100001 for row in rows)
    assert all(row[1] == "new" for row in rows)
    assert all(row[2] == "pending" for row in rows)


def test_seed_writes_submitted_event_per_request(tmp_path: Path) -> None:
    from scripts import seed_demo_data

    db = _fresh_db(tmp_path)
    seed_demo_data.seed(db)

    conn = sqlite3.connect(db)
    try:
        request_ids = {
            row[0]
            for row in conn.execute("SELECT request_id FROM purchase_requests")
        }
        event_request_ids = {
            row[0]
            for row in conn.execute(
                "SELECT request_id FROM request_events WHERE event_type = 'submitted'"
            )
        }
    finally:
        conn.close()

    assert request_ids == event_request_ids
    assert len(event_request_ids) == 5


def test_seed_is_idempotent_by_clearing_first(tmp_path: Path) -> None:
    from scripts import seed_demo_data

    db = _fresh_db(tmp_path)
    seed_demo_data.seed(db)
    seed_demo_data.seed(db)  # second call must not double-insert

    conn = sqlite3.connect(db)
    try:
        count = conn.execute("SELECT COUNT(*) FROM purchase_requests").fetchone()[0]
    finally:
        conn.close()

    assert count == 5


def test_seed_contains_duplicate_isbn_for_request_three(tmp_path: Path) -> None:
    from scripts import seed_demo_data

    db = _fresh_db(tmp_path)
    seed_demo_data.seed(db)

    conn = sqlite3.connect(db)
    try:
        raw_queries = [
            row[0]
            for row in conn.execute(
                "SELECT raw_query FROM purchase_requests ORDER BY created_ts"
            )
        ]
    finally:
        conn.close()

    # Request #3 is the one meant to trigger duplicate detection.
    assert "9780312577230" in raw_queries[2]
```

- [ ] **Step 2: Run the test to confirm it fails**

Run: `.venv/bin/pytest tests/unit/test_seed_demo_data.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.seed_demo_data'` (or similar import error).

- [ ] **Step 3: Commit the failing test**

```bash
git add tests/unit/test_seed_demo_data.py
git commit -m "test: add failing tests for demo-data seed script"
```

---

## Task 3: Implement the seed script

**Files:**
- Create: `scripts/seed_demo_data.py`
- Verify: `scripts/__init__.py` exists so pytest can import `scripts.seed_demo_data`.

- [ ] **Step 1: Check for scripts/__init__.py**

Run: `ls scripts/__init__.py 2>&1 || echo MISSING`
Expected: either the file lists, or `MISSING`.

- [ ] **Step 2: Create scripts/__init__.py if missing**

If the previous step printed `MISSING`:

Run: `touch scripts/__init__.py`

Otherwise skip.

- [ ] **Step 3: Write the seed script**

Create `scripts/seed_demo_data.py`:

```python
#!/usr/bin/env python3
"""Seed the suggest_purchase.db with 5 curated demo requests.

All requests are submitted by the test patron (barcode 12345678901234,
patron_record_id 100001). Each request showcases one bot capability; see
docs/superpowers/specs/2026-04-23-tailnet-demo-setup-design.md for the story.

Idempotent: existing rows for patron 100001 with a `demo:` request_id prefix
are cleared before insert, so repeated runs yield exactly 5 rows.
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

PATRON_RECORD_ID = 100001

# (request_id_suffix, format_preference, raw_query)
DEMO_REQUESTS: list[tuple[str, str, str]] = [
    (
        "01-yellowface",
        "book",
        "Yellowface by R.F. Kuang — ISBN 9780063250833. Saw a great review.",
    ),
    (
        "02-freetext",
        "book",
        "looking for that new book about AI by the guy from Google — "
        "blue cover. I think it came out last year?",
    ),
    (
        "03-thewomen",
        "book",
        "The Women by Kristin Hannah — ISBN 9780312577230",
    ),
    (
        "04-doi",
        "any",
        "Please acquire: https://doi.org/10.1038/s41586-023-06619-y — "
        "for the environmental science collection.",
    ),
    (
        "05-amazon-url",
        "ebook",
        "https://www.amazon.com/dp/9780385550932",
    ),
]


def seed(db_path: Path) -> None:
    """Clear previous demo rows and insert the 5 curated requests."""
    conn = sqlite3.connect(db_path)
    try:
        # Idempotency: wipe any prior demo rows (and their events).
        demo_ids = [row[0] for row in conn.execute(
            "SELECT request_id FROM purchase_requests WHERE request_id LIKE 'demo:%'"
        )]
        if demo_ids:
            placeholders = ",".join("?" for _ in demo_ids)
            conn.execute(
                f"DELETE FROM request_events WHERE request_id IN ({placeholders})",
                demo_ids,
            )
            conn.execute(
                f"DELETE FROM purchase_requests WHERE request_id IN ({placeholders})",
                demo_ids,
            )

        base_ts = datetime.now(UTC) - timedelta(hours=len(DEMO_REQUESTS))
        for offset, (suffix, fmt, raw_query) in enumerate(DEMO_REQUESTS):
            request_id = f"demo:{suffix}"
            created_ts = (base_ts + timedelta(hours=offset)).isoformat()
            conn.execute(
                """
                INSERT INTO purchase_requests (
                    request_id, created_ts, patron_record_id,
                    raw_query, format_preference, patron_notes,
                    status, bot_status
                )
                VALUES (?, ?, ?, ?, ?, NULL, 'new', 'pending')
                """,
                (request_id, created_ts, PATRON_RECORD_ID, raw_query, fmt),
            )
            conn.execute(
                """
                INSERT INTO request_events (
                    event_id, request_id, ts, actor_id, event_type, payload_json
                )
                VALUES (?, ?, ?, ?, 'submitted', NULL)
                """,
                (
                    f"evt:{suffix}:submit",
                    request_id,
                    created_ts,
                    f"patron:{PATRON_RECORD_ID}",
                ),
            )
        conn.commit()
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db", type=Path, default=Path("suggest_purchase.db"),
        help="Path to suggest_purchase.db",
    )
    args = parser.parse_args()
    if not args.db.exists():
        raise SystemExit(
            f"DB not found: {args.db}. Run scripts/init_db.py first."
        )
    seed(args.db)
    print(f"Seeded {len(DEMO_REQUESTS)} demo requests into {args.db}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run the seed-script tests to verify PASS**

Run: `.venv/bin/pytest tests/unit/test_seed_demo_data.py -v`
Expected: all 4 tests PASS.

- [ ] **Step 5: Run the full test suite as a sanity check**

Run: `.venv/bin/pytest tests/ -q`
Expected: all tests PASS (previously 335; now 339).

- [ ] **Step 6: Commit**

```bash
git add scripts/seed_demo_data.py scripts/__init__.py
git commit -m "feat: add demo-data seed script"
```

---

## Task 4: Manual smoke test of the seed + bot against a real DB

This is a non-code verification step that `demo-preflight.sh` will later automate. Run it once by hand so you know the pipeline produces the right output **before** you wrap it in a script.

- [ ] **Step 1: Reset the local DB**

Run:
```bash
rm -f suggest_purchase.db && uv run python scripts/init_db.py --db suggest_purchase.db
```

Expected: "Applied N migration(s)" and table list printed.

- [ ] **Step 2: Seed demo data**

Run: `uv run python scripts/seed_demo_data.py --db suggest_purchase.db`
Expected: `Seeded 5 demo requests into suggest_purchase.db`.

- [ ] **Step 3: Start fake Sierra in the background**

Run (in another terminal, or background):
```bash
uv run python scripts/fake_sierra.py --port 9009 &
```
Expected: `Fake Sierra API running at http://127.0.0.1:9009`.

- [ ] **Step 4: Run the bot once**

Run: `.venv/bin/python -m suggest_a_bot --db suggest_purchase.db --once`
Expected: bot processes 5 requests, exits 0.

- [ ] **Step 5: Inspect the results**

Run:
```bash
sqlite3 suggest_purchase.db "SELECT substr(request_id,6,15), bot_status, catalog_match, openlibrary_found FROM purchase_requests ORDER BY created_ts;"
```

Expected output (column order: id-suffix | bot_status | catalog_match | openlibrary_found):

```
01-yellowface   |completed|none |1
02-freetext     |completed|none |0
03-thewomen     |completed|exact|
04-doi          |completed|none |0
05-amazon-url   |completed|none |1
```

If `03-thewomen` shows anything other than `exact`, the ISBN in fake Sierra drifted — check `scripts/fake_sierra.py` for `9780312577230` in `b1000001`. If `01-yellowface` or `05-amazon-url` shows `openlibrary_found=0`, check Open Library is reachable (`curl https://openlibrary.org/api/books?bibkeys=ISBN:9780063250833 -I`).

- [ ] **Step 6: Stop fake Sierra**

Run: `pkill -f "scripts/fake_sierra.py"` (or Ctrl-C in its terminal).

- [ ] **Step 7: No commit** (this was a verification-only step; nothing changed on disk beyond the DB, which is gitignored).

---

## Task 5: Write scripts/demo-preflight.sh

**Files:**
- Create: `scripts/demo-preflight.sh`

- [ ] **Step 1: Write the preflight script**

Create `scripts/demo-preflight.sh`:

```bash
#!/bin/bash
# Demo preflight: idempotent, single-command bring-up for the 2026-04-24 demo.
#
# Produces:
#   - Fresh suggest_purchase.db with 5 curated demo requests, bot-processed.
#   - fake_sierra.py running on 127.0.0.1:9009.
#   - datasette running on 127.0.0.1:8001.
#   - tailscale serve fronting https://ray-desktop-ts.tail32b82.ts.net/ -> :8001.
#
# Usage: ./scripts/demo-preflight.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

LOG_DIR="$PROJECT_DIR/.demo-logs"
mkdir -p "$LOG_DIR"

: "${STAFF_ADMIN_PASSWORD:?STAFF_ADMIN_PASSWORD must be set in the environment before running preflight}"

echo "=== Demo preflight ==="

# 1. Reset DB.
echo "[1/7] Resetting DB..."
rm -f suggest_purchase.db
uv run python scripts/init_db.py --db suggest_purchase.db >/dev/null

# 2. Seed curated demo data.
echo "[2/7] Seeding demo data..."
uv run python scripts/seed_demo_data.py --db suggest_purchase.db

# 3. Ensure fake Sierra is running.
echo "[3/7] Starting fake Sierra (if needed)..."
if lsof -iTCP:9009 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "     fake Sierra already on :9009"
else
  nohup uv run python scripts/fake_sierra.py --port 9009 \
    > "$LOG_DIR/fake_sierra.log" 2>&1 &
  sleep 1
  echo "     started, log: $LOG_DIR/fake_sierra.log"
fi

# 4. Ensure Datasette is running.
echo "[4/7] Starting Datasette (if needed)..."
export SIERRA_API_BASE="http://127.0.0.1:9009/iii/sierra-api"
export SIERRA_CLIENT_KEY="dev_key"
export SIERRA_CLIENT_SECRET="dev_secret"
if lsof -iTCP:8001 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "     datasette already on :8001"
else
  nohup uv run datasette suggest_purchase.db \
    --config datasette.yaml --host 127.0.0.1 --port 8001 \
    > "$LOG_DIR/datasette.log" 2>&1 &
  sleep 2
  echo "     started, log: $LOG_DIR/datasette.log"
fi

# 5. Run the bot once so the staff view opens onto enriched data.
echo "[5/7] Running suggest-a-bot once..."
.venv/bin/python -m suggest_a_bot --db suggest_purchase.db --once \
  > "$LOG_DIR/bot.log" 2>&1
echo "     done, log: $LOG_DIR/bot.log"

# 6. Tailscale serve (idempotent).
echo "[6/7] Configuring tailscale serve..."
tailscale serve --bg --https=443 http://127.0.0.1:8001 >/dev/null
tailscale serve status

# 7. Print the demo card.
TAILNET_URL="https://ray-desktop-ts.tail32b82.ts.net/"
echo ""
echo "[7/7] === Demo ready ==="
echo "  Public URL (tailnet only): ${TAILNET_URL}suggest-purchase"
echo "  Staff login:               ${TAILNET_URL}suggest-purchase/staff-login"
echo "  Staff table view:          ${TAILNET_URL}suggest_purchase/purchase_requests"
echo ""
echo "  Patron creds: 12345678901234 / 1234"
echo "  Staff creds:  admin / ${STAFF_ADMIN_PASSWORD}"
echo ""
echo "  Demo requests (in walkthrough order):"
sqlite3 suggest_purchase.db \
  "SELECT '    ' || request_id || '  [' || COALESCE(catalog_match,'?') || ']  ' || substr(raw_query, 1, 60) FROM purchase_requests ORDER BY created_ts;"
echo ""
echo "  Logs: $LOG_DIR/"
echo "  Teardown: ./scripts/demo-teardown.sh"
```

- [ ] **Step 2: Make the script executable**

Run: `chmod +x scripts/demo-preflight.sh`

- [ ] **Step 3: Confirm `tailscale serve` syntax on this host**

Run: `tailscale serve --help 2>&1 | head -30`
Expected: help output lists `--bg` and `--https=<port>`. If the installed Tailscale CLI uses different syntax (older versions: `tailscale serve https / http://127.0.0.1:8001`), adjust step 6 of the preflight script to match. **Do not commit a script that doesn't parse on this host.**

- [ ] **Step 4: Dry-run preflight end-to-end**

Run: `STAFF_ADMIN_PASSWORD="admin" ./scripts/demo-preflight.sh`
Expected: all 7 sections print; final "Demo ready" block shows 5 demo requests; `tailscale serve status` shows the `:443` → `http://127.0.0.1:8001` mapping.

- [ ] **Step 5: Verify the public URL from this host**

Run: `curl -sS -o /dev/null -w "%{http_code}\n" https://ray-desktop-ts.tail32b82.ts.net/suggest-purchase`
Expected: `200` (or `302` if it redirects to login).

- [ ] **Step 6: Commit**

```bash
git add scripts/demo-preflight.sh
git commit -m "feat: add demo preflight script"
```

---

## Task 6: Write scripts/demo-teardown.sh

**Files:**
- Create: `scripts/demo-teardown.sh`

- [ ] **Step 1: Write the teardown script**

Create `scripts/demo-teardown.sh`:

```bash
#!/bin/bash
# Tear down the demo: stop Datasette, fake Sierra, and tailscale serve.
#
# Usage: ./scripts/demo-teardown.sh

set -uo pipefail  # no -e: we want best-effort shutdown

echo "=== Demo teardown ==="

echo "[1/3] Stopping Datasette..."
pkill -f "datasette suggest_purchase.db" 2>/dev/null && echo "     stopped" || echo "     not running"

echo "[2/3] Stopping fake Sierra..."
pkill -f "scripts/fake_sierra.py" 2>/dev/null && echo "     stopped" || echo "     not running"

echo "[3/3] Resetting tailscale serve..."
tailscale serve reset && echo "     reset"

echo ""
echo "Demo stopped. To bring back up: ./scripts/demo-preflight.sh"
```

- [ ] **Step 2: Make executable**

Run: `chmod +x scripts/demo-teardown.sh`

- [ ] **Step 3: Run it to verify clean shutdown**

Run: `./scripts/demo-teardown.sh`
Expected: three "stopped" or "not running" lines, plus "reset". No Python tracebacks.

- [ ] **Step 4: Verify ports are free**

Run: `lsof -iTCP:8001 -sTCP:LISTEN; lsof -iTCP:9009 -sTCP:LISTEN; echo done`
Expected: just `done` (no listening processes).

- [ ] **Step 5: Commit**

```bash
git add scripts/demo-teardown.sh
git commit -m "feat: add demo teardown script"
```

---

## Task 7: Write docs/DEMO.md

**Files:**
- Create: `docs/DEMO.md`

- [ ] **Step 1: Write the runbook**

Create `docs/DEMO.md`:

````markdown
# Demo Runbook — 2026-04-24

Stakeholder demo for Ray's manager + the Materials Selection & Acquisition Manager.
Audience is already familiar with Datasette — lean into the table view, don't apologize for it.

## URL + credentials

- **Public URL (tailnet only):** https://ray-desktop-ts.tail32b82.ts.net/suggest-purchase
- **Staff login:** https://ray-desktop-ts.tail32b82.ts.net/suggest-purchase/staff-login
- **Staff table view:** https://ray-desktop-ts.tail32b82.ts.net/suggest_purchase/purchase_requests
- **Patron creds:** `12345678901234 / 1234`
- **Staff creds:** `admin / $STAFF_ADMIN_PASSWORD`

## Bring up / tear down

```bash
export STAFF_ADMIN_PASSWORD=<set-this-first>
./scripts/demo-preflight.sh       # one command, demo-ready
./scripts/demo-teardown.sh        # after the demo
```

Preflight logs land in `.demo-logs/`.

## Walkthrough script (~5 min)

### 1. Patron view (60s)

Open the public URL on the laptop. Log in with the patron creds. Submit one free-text
request live so they see what a patron sees. Land on confirmation. Click **My Requests**
— show the just-submitted row plus the 5 seeded ones, each with a status.

### 2. Staff view (3 min)

Log out as patron, log in as staff. Open the `purchase_requests` table (Datasette view —
they know Datasette, use it confidently). Filter to `bot_status = completed`. Walk
through each seeded request in order:

| # | Request (`request_id`) | What to say |
| --- | --- | --- |
| 1 | `demo:01-yellowface` | "Bot pulled the real title/author/publish year from Open Library. Selector doesn't have to look this up." |
| 2 | `demo:02-freetext`  | "No identifier here — today this falls to the selector. M4 input refinement will solve exactly this case." (Honest about the gap.) |
| 3 | `demo:03-thewomen`  | "Bot checked our catalog — we already have this. Duplicate caught before it hits the order queue." |
| 4 | `demo:04-doi`       | "DOI extraction — handles scholarly material too, not just books." |
| 5 | `demo:05-amazon-url`| "Patron pasted an Amazon link. Bot pulled the ISBN from the URL and enriched from Open Library." |

Pick one request (suggest #3) and update its status to `in_review` live, then show the
`request_events` row that captured the change.

### 3. Close (60s)

Open `request_events` — every status change, every bot run, every login is audited.
Mention what's next:

- **M4** — LLM input refinement (solves request #2's gap)
- **Consortium check** — OhioLINK/SearchOHIO availability
- **Selection guidance** — LLM-generated staff-facing assessments

## Fallbacks if something breaks

- **Tailnet URL won't load from the laptop:** fall back to this host's browser at
  `http://127.0.0.1:8001/suggest-purchase`. Tailnet delivery is a convenience, not the feature.
- **Bot fields look empty:** run `.venv/bin/python -m suggest_a_bot --db suggest_purchase.db --once`
  in a second terminal, then refresh.
- **Login fails with 401 or rate limit:** `sqlite3 suggest_purchase.db "DELETE FROM login_attempts;"`
  then retry. Rate limit is 5 attempts in 15 minutes.
- **Nothing loads at all:** `./scripts/demo-teardown.sh && ./scripts/demo-preflight.sh` —
  ~15 seconds back to clean state.
- **Tailscale serve lost its cert:** `sudo tailscale cert ray-desktop-ts.tail32b82.ts.net`
  then re-run preflight.

## After the demo

```bash
./scripts/demo-teardown.sh
```

Demo DB is disposable — the next `./scripts/dev.sh` run will reinitialize it.
````

- [ ] **Step 2: Confirm Markdown renders**

Run: `wc -l docs/DEMO.md`
Expected: a positive line count (rough check that the heredoc landed cleanly).

- [ ] **Step 3: Commit**

```bash
git add docs/DEMO.md
git commit -m "docs: add demo runbook for 2026-04-24"
```

---

## Task 8: Cross-device smoke test from a second tailnet device

This is the final acceptance gate: **the demo works from the actual device you'll present on.** Do this at least once the night before.

- [ ] **Step 1: Ensure preflight has run**

Run: `./scripts/demo-preflight.sh`
Expected: "Demo ready" block with 5 requests.

- [ ] **Step 2: From your laptop / tablet (on the same tailnet), open the public URL**

In that device's browser, open: `https://ray-desktop-ts.tail32b82.ts.net/suggest-purchase`

Expected: green padlock, patron login form renders. If you see a cert warning, Tailscale HTTPS isn't provisioning — run `sudo tailscale cert ray-desktop-ts.tail32b82.ts.net` on the host and retry.

- [ ] **Step 3: Run through the full walkthrough end-to-end**

On the laptop/tablet:
1. Log in as patron `12345678901234 / 1234`.
2. Submit a new free-text request.
3. Land on confirmation; click "My Requests"; see the new request plus the 5 seeded ones.
4. Log out.
5. Log in at `/suggest-purchase/staff-login` as `admin / $STAFF_ADMIN_PASSWORD`.
6. Open `/suggest_purchase/purchase_requests` — verify bot fields are populated for all 5 seeded requests.
7. Open one request, update its status — confirm it updates and a new row appears in `request_events`.

Expected: every step completes without error. If any step fails, see the Fallbacks section of `docs/DEMO.md`.

- [ ] **Step 4: Reset the DB before demo morning**

After the rehearsal, leave the host in a known-good state:

Run: `./scripts/demo-preflight.sh`
Expected: clean "Demo ready" output with exactly 5 demo requests (no leftover test submissions from rehearsal).

- [ ] **Step 5: No commit** — this is a verification-only step.

---

## Self-review notes

- **Spec coverage:** Part 1 (deployment) → Tasks 1, 5, 8. Part 2 (seeding) → Tasks 2, 3, 4. Part 3 (preflight + runbook) → Tasks 5, 6, 7. Cross-device acceptance → Task 8.
- **Deviation from spec:** spec listed `scripts/fake_sierra.py` under "Modified files" for adding a known-owned ISBN. It already contains `9780312577230` ("The Women"), so no modification is needed. Plan reuses the existing fixture. Spec file is not wrong (it hedged with "if missing"), but the modified-files table in the spec should eventually be updated — not blocking the demo, flag it in a follow-up.
- **Placeholder scan:** no `TBD`, `TODO`, or "add appropriate" hand-waves in any task.
- **Type/path consistency:** all task steps reference `scripts/seed_demo_data.py`, `suggest_purchase.db`, `STAFF_ADMIN_PASSWORD`, `ray-desktop-ts.tail32b82.ts.net` consistently; the five request IDs (`demo:01-yellowface` … `demo:05-amazon-url`) are referenced identically across the seed script, preflight output, and DEMO.md.

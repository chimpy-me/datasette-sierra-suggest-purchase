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
./scripts/demo-preflight.sh       # one command, demo-ready (~10s)
./scripts/demo-teardown.sh        # after the demo
```

Preflight logs land in `.demo-logs/`. Preflight always kills any stale
Datasette/fake-Sierra on :8001/:9009 and re-seeds from scratch, so it's safe
to re-run between rehearsals.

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
- **Login fails with 401 or rate limit:** rate limit is 5 attempts in 15 minutes. To
  clear it, run:
  ```bash
  .venv/bin/python -c "import sqlite3; sqlite3.connect('suggest_purchase.db').execute('DELETE FROM login_attempts').connection.commit()"
  ```
  (The `sqlite3` CLI isn't installed on this host — use the venv's Python.)
- **Nothing loads at all:** `./scripts/demo-teardown.sh && ./scripts/demo-preflight.sh` —
  ~15 seconds back to clean state.
- **Tailscale serve lost its cert:** `sudo tailscale cert ray-desktop-ts.tail32b82.ts.net`
  then re-run preflight.

## After the demo

```bash
./scripts/demo-teardown.sh
```

Demo DB is disposable — the next `./scripts/dev.sh` or `./scripts/demo-preflight.sh`
run will reinitialize it.

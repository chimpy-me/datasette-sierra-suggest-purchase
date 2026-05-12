# Hot Tickets — Design

**Date:** 2026-05-11
**Status:** Design approved; implementation plan pending
**Audience:** Implementation agents and future-Ray
**Goal:** Patrons subscribe to "interests" (author or subject + format, optional branch). When matching items arrive in CHPL's catalog, the system stages candidate holds in the patron's queue. Patron one-clicks to confirm; system places the hold via Sierra.

---

## 1. Why this lives here

"Hot Tickets" is conceptually a sibling product to Suggest-a-Purchase, not part of it:

| | Suggest-a-Purchase | Hot Tickets |
|---|---|---|
| Surface | Patron asks for things the library **doesn't own yet** | Patron is notified about things the library **does own** (just not held by them yet) |
| Staff workflow | Review / order | None routinely; abuse-handling only |
| Audit pressure | Moderate | High (system places real holds in the patron's name) |
| Sierra surface | Patron auth + catalog read | Patron auth + catalog read + **new-acquisitions feed** + **place hold** |

We ship Hot Tickets as a **parallel package** in the same repo (`src/hot_tickets/` alongside `src/suggest_a_bot/`). Same DB, same Datasette deployment, same patron-auth flow, same staff-UI pattern. Shared infrastructure where it's free; clean package boundary so a future spin-out is a directory move, not a refactor.

---

## 2. Scope

### In scope (MVP)

- **Spine pipeline:** Subscriptions + new-acquisitions signal + exact-match engine + stage-and-confirm hold placement.
- **Single-axis subscriptions:** `axis ∈ {author, subject}`, plus required `format` and optional `branch`.
- **Stage + 1-click confirm action model.** No auto-placement of holds without the patron's explicit per-match click.
- **In-app notification only.** Patron checks `/hot-tickets/queue` when they choose to. No email, no SMS.
- **Patron CRUD over subscriptions:** create, pause, resume, soft-delete. No in-place edit.
- **Match queue lifecycle:** `pending → confirmed | dismissed | expired`. 14-day expiration.
- **Staff surface:** Datasette table views of the four new tables. One escape-hatch admin route for abuse cases. No bulk ops, no custom dashboard.
- **Matcher timer:** systemd quadlet timer at `OnUnitActiveSec=30min`, mirroring `suggest-a-bot`.
- **Expiration timer:** separate daily systemd quadlet timer that runs the match-expiration sweep. Decoupled from the matcher so DB hygiene continues even if Sierra is unreachable.
- **Fake-Sierra extensions** so the pipeline is end-to-end testable without real Sierra.

### Out of scope (future milestones)

- **M2 — Semantic matching.** Embedding-based subscriptions ("cozy mysteries", "films like *Past Lives*"). Out of MVP.
- **M3 — Reading-history-derived subscriptions.** For patrons with Sierra `readingHistoryActivated`. Out of MVP.
- **M4 — Curated monthly stable.** Staff/algorithm picks ~N titles per month; subscriptions scoped to that stable. Out of MVP.
- **Email / SMS notifications.** In-app only for MVP.
- **In-place subscription editing.** Pause + delete + recreate is the MVP loop.
- **Multi-axis subscriptions** (`author AND subject AND format`). Patron creates multiple single-axis subs instead.
- **Auto-placement (no per-match confirm).** Stage-and-confirm only.

---

## 3. Architecture

### 3.1 Package layout

```
src/hot_tickets/
    __init__.py              # Datasette hook exports
    plugin.py                # Datasette routes (patron + staff endpoints)
    models.py                # Subscription, Match, Run, Event dataclasses + DB ops
    matcher.py               # Pipeline: source → engine → persister
    sierra_ext.py            # SierraClient extensions: list_new_acquisitions, place_hold
    normalize.py             # Author/subject canonicalization
    formats.py               # Sierra materialType code → friendly name mapping
    run.py                   # CLI entry point (mirrors suggest_a_bot.run)
    templates/
        landing.html
        sub_form.html
        my_subs.html
        my_queue.html
        match_card.html
    migrations/
        0007_hot_tickets_schema.sql
```

The matcher pipeline borrows the stage pattern from `suggest_a_bot`:

```
NewAcquisitionsSource.fetch_since(watermark)
    → for each bib:
        MatchingEngine.match(bib, active_subs)
            → Persister.queue(match)        # dedupes against existing pending+confirmed for same (patron, bib)
    → update watermark
```

`NewAcquisitionsSource` is an interface. MVP ships two implementations:
- `FakeSierraNewAcquisitionsSource` — drives the test suite and demo seeding.
- `SierraNewAcquisitionsSource` — real CHPL Sierra. Sits behind the same interface; depends on resolving §7 research items.

### 3.2 Data model

Migration `0007_hot_tickets_schema.sql` creates four tables.

```sql
CREATE TABLE hot_ticket_subscriptions (
    subscription_id    TEXT PRIMARY KEY,                 -- uuid4
    patron_record_id   INTEGER NOT NULL,                 -- Sierra patron id
    axis               TEXT    NOT NULL,                 -- 'author' | 'subject'
    axis_value_raw     TEXT    NOT NULL,                 -- patron's original input: 'Stephen King' / 'cozy mysteries'
    axis_value         TEXT    NOT NULL,                 -- normalized for matching: 'KING, STEPHEN' / 'COZY MYSTERIES'
    format_code        TEXT    NOT NULL,                 -- 'book' | 'audiobook' | 'large_print' | 'dvd' | 'bluray' | 'music' | 'ebook' | 'eaudio'
    branch_code        TEXT,                             -- nullable; null = any branch
    status             TEXT    NOT NULL DEFAULT 'active',-- 'active' | 'paused' | 'deleted'
    label              TEXT,                             -- patron-supplied nickname
    created_ts         TEXT    NOT NULL,
    updated_ts         TEXT,
    CHECK (axis IN ('author', 'subject')),
    CHECK (status IN ('active', 'paused', 'deleted'))
);
CREATE INDEX idx_hot_ticket_subscriptions_patron
    ON hot_ticket_subscriptions(patron_record_id, status);

CREATE TABLE hot_ticket_matches (
    match_id           TEXT PRIMARY KEY,                 -- uuid4
    subscription_id    TEXT NOT NULL,                    -- attributed sub (first matching)
    patron_record_id   INTEGER NOT NULL,
    bib_record_id      TEXT NOT NULL,                    -- Sierra bib id
    matched_ts         TEXT NOT NULL,
    -- Snapshot of bib at match time (so queue UI doesn't re-hit Sierra per row)
    bib_title          TEXT,
    bib_author         TEXT,
    bib_format         TEXT,
    bib_branch         TEXT,                             -- snapshot: location code of first item; null if multi-branch or no items yet attached
    -- Audit reasoning
    match_reason_json  TEXT,                             -- {"axis":"author","axis_value":"KING, STEPHEN","matched_field":"100$a","also_matched_sub_ids":[...]}
    -- Lifecycle
    status             TEXT NOT NULL DEFAULT 'pending',  -- 'pending' | 'confirmed' | 'dismissed' | 'expired'
    confirmed_ts       TEXT,
    sierra_hold_id     TEXT,                             -- set after successful confirm
    expires_ts         TEXT NOT NULL,                    -- matched_ts + 14 days
    FOREIGN KEY (subscription_id) REFERENCES hot_ticket_subscriptions(subscription_id),
    CHECK (status IN ('pending', 'confirmed', 'dismissed', 'expired'))
);
CREATE INDEX idx_hot_ticket_matches_patron_status
    ON hot_ticket_matches(patron_record_id, status);
CREATE UNIQUE INDEX idx_hot_ticket_matches_dedup
    ON hot_ticket_matches(patron_record_id, bib_record_id)
    WHERE status != 'expired';

CREATE TABLE hot_ticket_runs (
    run_id                  TEXT PRIMARY KEY,
    started_ts              TEXT NOT NULL,
    completed_ts            TEXT,
    status                  TEXT NOT NULL DEFAULT 'running',  -- 'running' | 'completed' | 'error'
    new_items_fetched       INTEGER DEFAULT 0,
    matches_created         INTEGER DEFAULT 0,
    errors                  INTEGER DEFAULT 0,
    sierra_high_watermark   TEXT                                -- resume point for next run (ISO ts)
);

CREATE TABLE hot_ticket_events (
    event_id          TEXT PRIMARY KEY,
    ts                TEXT NOT NULL,
    actor_id          TEXT NOT NULL,                      -- 'patron:100001' | 'system:matcher' | 'staff:admin'
    event_type        TEXT NOT NULL,                      -- see event taxonomy below
    subscription_id   TEXT,                               -- nullable
    match_id          TEXT,                               -- nullable
    payload_json      TEXT
);
CREATE INDEX idx_hot_ticket_events_ts ON hot_ticket_events(ts);
```

**Event taxonomy:**
- `sub_created`, `sub_paused`, `sub_resumed`, `sub_deleted`, `sub_disabled_by_staff`
- `run_started`, `run_completed`, `run_errored`
- `match_created`, `match_confirmed`, `match_dismissed`, `match_expired`
- `hold_placed`, `hold_failed` (carry Sierra response in `payload_json`)
- `match_cap_reached` (sub generated more than the per-run cap)

**Dedup rule:** the partial unique index on `(patron_record_id, bib_record_id) WHERE status != 'expired'` enforces one non-expired match per (patron, bib) regardless of how many of the patron's subs matched. The Persister inserts with `ON CONFLICT DO NOTHING`; the first matching sub wins attribution and the rest are appended to `match_reason_json.also_matched_sub_ids`.

**Permanence by status** (intentional MVP limitation):
- `confirmed` rows are permanent — the patron has the hold; re-queueing the same bib serves no purpose.
- `dismissed` rows are permanent — the patron said no; we honor that.
- `expired` rows are *not* blocking — if the bib re-acquires later (or another item of the same bib appears), the patron can be re-queued. This gives "Recently expired" a second-chance semantics if the cataloging side keeps adding copies.

### 3.3 SierraClient extensions

```python
# sierra_ext.py — mixin or subclass of existing SierraClient

def list_new_acquisitions(
    self,
    since: datetime,
    limit: int = 50,
    cursor: Optional[str] = None,
) -> NewAcquisitionsPage:
    """Page of bibs created at or after `since`, ordered by createdDate ascending."""

def place_hold(
    self,
    patron_record_id: int,
    bib_record_id: str,
    pickup_location_code: Optional[str] = None,
) -> PlaceHoldResult:
    """Place a bib-level hold. Pickup defaults to patron's home_library.
    Returns hold_id on success or a typed error: HoldLimitReached / DuplicateHold / NoItemsAvailable / SierraUnavailable.
    """
```

Both methods are first-class on the existing `SierraClient` so `suggest_a_bot` can use them in future milestones if needed.

---

## 4. Behavior

### 4.1 Patron routes

| Method | Path | Purpose |
|---|---|---|
| GET  | `/hot-tickets` | Landing — your subs + pending-queue count |
| GET  | `/hot-tickets/subscriptions/new` | Create form |
| POST | `/hot-tickets/subscriptions` | Create |
| POST | `/hot-tickets/subscriptions/<id>/pause` | Pause |
| POST | `/hot-tickets/subscriptions/<id>/resume` | Resume |
| POST | `/hot-tickets/subscriptions/<id>/delete` | Soft-delete (status='deleted') |
| GET  | `/hot-tickets/queue` | List pending matches |
| POST | `/hot-tickets/matches/<id>/confirm` | Place hold via Sierra |
| POST | `/hot-tickets/matches/<id>/dismiss` | Drop the match |

All require patron session (existing `ds_actor` cookie). CSRF tokens on every POST.

### 4.2 Subscription create form

| Field | Type | Notes |
|---|---|---|
| Track | Radio: Author / Subject | Required |
| Value | Text | Required. Hint: "e.g., `King, Stephen` — Sierra's last-name-first convention." Server stores raw input as `axis_value_raw` and normalized form (see §3.1 `normalize.py`) as `axis_value`. UI displays raw; matcher uses normalized. |
| Format | Select | Required. Options sourced from `formats.py`. |
| Branch | Select | Optional. Default "Any branch". Options sourced from the `hot_tickets.branches` plugin-config block in `datasette.yaml` / `datasette-quadlet.yaml` (a list of `{code, display_name}` entries shipped per deployment). |
| Nickname | Text | Optional. Patron's own label for the sub. |

### 4.3 Queue card

```
┌──────────────────────────────────────────────────────────────┐
│  [cover]   Title of the Book                                 │
│            Author Name · Audiobook · Lands at Main           │
│            Matched 2 days ago via your "Stephen King" sub    │
│            [ Confirm hold ]   [ Dismiss ]                    │
└──────────────────────────────────────────────────────────────┘
```

On **Confirm**: POST → place hold via Sierra → on success update `status='confirmed'`, `confirmed_ts`, `sierra_hold_id`; emit `hold_placed` event; show "Hold placed at Main. You're #3 in line." On Sierra error: keep match `pending`, surface error inline, emit `hold_failed` event.

On **Dismiss**: `status='dismissed'`; emit `match_dismissed` event. The dedup index keeps this bib out of the patron's queue permanently for any sub.

`/hot-tickets/queue` shows **pending matches only** as its primary view, with a collapsible "Recently expired (last 7 days)" section below for awareness of what aged out. Confirmed and dismissed matches are not surfaced to the patron — confirmed holds live in the patron's Sierra account (their library catalog's My Account page); dismissed matches are intentionally hidden so the queue stays clean. The dedup index prevents either state from re-queuing.

**Pickup location resolution on confirm:** if the matched subscription has `branch_code` set, that's the pickup. Otherwise, `place_hold` is called with `pickup_location_code=None` and Sierra resolves to the patron's `home_library` server-side. No pickup-location prompt in the MVP confirm UI; future versions can add a per-match override.

### 4.4 Staff surface

- Datasette table views for `hot_ticket_subscriptions`, `hot_ticket_matches`, `hot_ticket_runs`, `hot_ticket_events`. Read-only via the existing principal-type=staff gate.
- Escape-hatch admin route `POST /-/hot-tickets/subscriptions/<id>/disable` for abuse cases. Sets `status='deleted'` and emits `sub_disabled_by_staff` with staff actor id.
- No bulk ops, no custom dashboard, no edit UI in MVP. Staff intervention is exceptional, not routine.

### 4.5 Matcher timer

New quadlet pair, mirroring `suggest-a-bot`:

```
deploy/quadlet/hot-tickets-matcher.container
deploy/quadlet/hot-tickets-matcher.timer
```

Timer settings: `OnBootSec=3min`, `OnUnitActiveSec=30min`, `Persistent=true`. Twice the bot's cadence — new acquisitions don't change that fast, and we don't want to hammer Sierra.

CLI: `python -m hot_tickets.run --match --config datasette-quadlet.yaml --db /data/suggest_purchase.db --once`

**Watermark logic:**
- Each run reads `MAX(sierra_high_watermark) FROM hot_ticket_runs WHERE status='completed'`.
- First run falls back to `(now - 7 days)` or a configured `bootstrap_since`.
- Process bibs in `createdDate` ascending order; commit watermark per bib (crash-safe — a crash mid-run never loses progress, just re-processes the in-flight bib).
- Overlap last 5 minutes each run to absorb clock skew; the `(patron, bib)` dedup index makes re-processed rows idempotent.

**Per-run caps:**
- Per-sub: 10 matches per run (configurable). Excess dropped, `match_cap_reached` event emitted, UI surfaces "this sub matches a lot — consider narrowing it" hint.
- Per-run: no hard cap on bibs processed; a noisy cataloging day just makes the run longer.

### 4.6 Expiration timer

Separate quadlet pair from the matcher — pure DB sweep, no Sierra dependency, no shared failure mode:

```
deploy/quadlet/hot-tickets-expire.container
deploy/quadlet/hot-tickets-expire.timer
```

Timer settings: `OnCalendar=daily`, `Persistent=true`. Daily is plenty — expiration is calendar-bound, not signal-driven.

CLI: `python -m hot_tickets.run --expire --config datasette-quadlet.yaml --db /data/suggest_purchase.db`

The sweep query:

```sql
UPDATE hot_ticket_matches
SET status = 'expired'
WHERE status = 'pending' AND expires_ts < datetime('now')
```

Emit `match_expired` event per row updated. The unique dedup index's `WHERE status != 'expired'` partial predicate means a freshly expired row immediately stops blocking re-queue of the same (patron, bib) pair if the bib resurfaces.

---

## 5. Error handling

| Case | Behavior |
|---|---|
| Sierra new-acquisitions API down | Run `status='error'`, watermark **not** advanced, retried next cycle. Three consecutive failed runs → staff Datasette view surfaces. |
| Sub matches huge volume in one run | Per-sub soft cap (default 10). Excess dropped, `match_cap_reached` event logged. Patron UI shows narrowing hint. |
| Patron at Sierra hold limit on confirm | Sierra error surfaced inline; match stays `pending` so patron can confirm later after resolving holds. |
| Patron already holds this bib | Sierra returns duplicate-hold → match → `dismissed`, `reason='already_held'`. Clear message to patron. |
| Bib has no items available at confirm time | Sierra returns no-items → `dismissed`, `reason='no_items_available'`. |
| Sub never matches anything | After 30 days with zero matches, UI surfaces "double-check the spelling?" hint. No auto-delete. |
| Patron auth expired between match and confirm | Bounce to login with `returnTo=/hot-tickets/queue`. |
| Two of patron's subs match same bib | One match row per (patron, bib) per the unique index. First matching sub wins attribution; others appended to `match_reason_json.also_matched_sub_ids`. |
| Matcher run crashes mid-bib | Watermark is committed per-bib; restart resumes from same point. Dedup index absorbs the one re-processed row. |

---

## 6. Testing strategy

Mirror the existing project's pattern: unit + integration, fake-Sierra-backed for end-to-end. Same `.venv/bin/pytest tests/ -v` workflow. Target ~30 new tests (project total ~335 → ~365).

### 6.1 Unit tests

| File | What it covers |
|---|---|
| `tests/unit/test_hot_tickets_normalize.py` | Author/subject canonicalization round-trips. "Stephen King" / "King, Stephen" / "S. King" → same key. Subject heading case/punctuation folding. Umlauts, hyphens, initials with periods. |
| `tests/unit/test_hot_tickets_matcher_engine.py` | `(sub, bib) → bool` truth table: axis match, format match, branch match (None = wildcard), all-pass and any-fail combinations. |
| `tests/unit/test_hot_tickets_dedup.py` | Same (patron, bib) in one run → one match. Across runs (already pending) → no duplicate. After dismissal → no re-queue. After confirm → no re-queue. |
| `tests/unit/test_hot_tickets_watermark.py` | Empty DB → bootstrap fallback. Previous completed run → resumes from its watermark. Errored run → does not advance watermark. Crash mid-run → resumes from last committed bib. |
| `tests/unit/test_hot_tickets_models.py` | Sub CRUD, status transitions, expiration sweep query, event emission. |
| `tests/unit/test_hot_tickets_cli.py` | `python -m hot_tickets.run --match` and `--expire` dispatch to the right code paths; unknown / missing flags error cleanly. |
| `tests/unit/test_hot_tickets_schema.py` | Migration applies cleanly; indexes exist; CHECK constraints reject bad values; unique dedup index works. |

### 6.2 Integration tests

| File | What it covers |
|---|---|
| `tests/integration/test_hot_tickets_subscription_flow.py` | Patron login → create sub → list subs → pause → resume → delete. CSRF and permission checks. |
| `tests/integration/test_hot_tickets_queue_flow.py` | Seed matches → patron logs in → `/queue` renders them → confirm → fake-Sierra `place_hold` called → match `status='confirmed'`, `hold_placed` event recorded. |
| `tests/integration/test_hot_tickets_matcher_end_to_end.py` | Fake-Sierra emits new bibs via `list_new_acquisitions` → run matcher → expected matches in DB → run again → no duplicates → watermark advanced correctly. |
| `tests/integration/test_hot_tickets_errors.py` | Fake-Sierra returns `HoldLimitReached` / `DuplicateHold` / `NoItemsAvailable` at confirm time → match disposition correct, error visible to patron. New-acquisitions endpoint failing → run errors cleanly, watermark untouched. |
| `tests/integration/test_hot_tickets_permissions.py` | Patron A cannot see patron B's subs or queue. Anonymous cannot reach any `/hot-tickets/*` endpoint. Staff can read Datasette tables. |

### 6.3 Fake-Sierra extensions

`scripts/fake_sierra.py` gains:

- `GET /v6/bibs?createdDate=[since,]` — returns paginated bibs from a configurable in-memory fixture. Page-size, cursor, ordering semantics match what the real Sierra exposes (pending §7.1 confirmation).
- `POST /v6/patrons/{id}/holds/requests` — accepts and returns a hold_id; configurable per-bib to fail with `hold_limit_reached` / `duplicate_hold` / `no_items_available` so the error-path tests can exercise each branch.

Fixtures live in `tests/fixtures/hot_tickets/` (new directory) so they're shareable between unit and integration tests.

---

## 7. Open research questions (not blockers for spec, but required before `SierraNewAcquisitionsSource` is implementable)

These are real unknowns about CHPL's Sierra surface that affect the real-Sierra implementation. The MVP spec is shippable end-to-end against fake-Sierra; the real-Sierra adapter is a follow-on task once these resolve.

1. **New-acquisitions endpoint contract.** Most likely `GET /v6/bibs?createdDate=[since,]&fields=id,title,author,materialType,locations,callNumber,publishYear,subjects`. Confirm pagination semantics (limit/offset vs. cursor), ordering guarantees on `createdDate`, and max page size against CHPL's Sierra. Worst case: roll up from `GET /v6/items` ourselves.
2. **Author/subject canonical fields.** Is `bib.author` the right field, or do we need MARC `100$a`? Is `bib.subjects[]` already-normalized LCSH, or do we need to fold from `6XX$a`? Determines `normalize.py`'s input shape.
3. **Format codes.** Sierra `materialType.code` is a single character that varies per install. We need CHPL's actual code-to-friendly-name mapping. Hardcode in `formats.py` from CHPL's `materialTypes` admin table.
4. **Branch codes.** Sierra location codes (`maine`, `avon`, etc.). Pull once into a config-shipped lookup.
5. **Hold-placement endpoint params.** `POST /v6/patrons/{id}/holds/requests` body shape: `recordType`, `recordNumber`, `pickupLocation`. Pickup default: patron's `home_library`. Confirm against CHPL's API.
6. **Hold-limit / duplicate-hold error shapes.** Specific Sierra error codes and messages for "over hold limit" vs. "already holds this bib" vs. "no items to fill from." Need these for the dispatch in `confirm` handler.
7. **`patrons[id].readingHistoryActivated`.** For M3 (reading-history-derived subscriptions). Not used in MVP but worth confirming the field name now so the data model is forward-compatible.

---

## 8. Files touched

### New

- `src/hot_tickets/__init__.py`
- `src/hot_tickets/plugin.py`
- `src/hot_tickets/models.py`
- `src/hot_tickets/matcher.py`
- `src/hot_tickets/sierra_ext.py`
- `src/hot_tickets/normalize.py`
- `src/hot_tickets/formats.py`
- `src/hot_tickets/run.py`
- `src/hot_tickets/templates/landing.html`
- `src/hot_tickets/templates/sub_form.html`
- `src/hot_tickets/templates/my_subs.html`
- `src/hot_tickets/templates/my_queue.html`
- `src/hot_tickets/templates/match_card.html`
- `src/hot_tickets/migrations/0007_hot_tickets_schema.sql`
- `tests/unit/test_hot_tickets_normalize.py`
- `tests/unit/test_hot_tickets_matcher_engine.py`
- `tests/unit/test_hot_tickets_dedup.py`
- `tests/unit/test_hot_tickets_watermark.py`
- `tests/unit/test_hot_tickets_models.py`
- `tests/unit/test_hot_tickets_schema.py`
- `tests/unit/test_hot_tickets_cli.py`
- `tests/integration/test_hot_tickets_subscription_flow.py`
- `tests/integration/test_hot_tickets_queue_flow.py`
- `tests/integration/test_hot_tickets_matcher_end_to_end.py`
- `tests/integration/test_hot_tickets_errors.py`
- `tests/integration/test_hot_tickets_permissions.py`
- `tests/fixtures/hot_tickets/` (directory)
- `deploy/quadlet/hot-tickets-matcher.container` (depends on quadlet migration shipping first)
- `deploy/quadlet/hot-tickets-matcher.timer`
- `deploy/quadlet/hot-tickets-expire.container`
- `deploy/quadlet/hot-tickets-expire.timer`

### Modified

- `pyproject.toml` — register `hot_tickets` as a Datasette plugin entry point.
- `scripts/init_db.py` — register migration 0007.
- `scripts/fake_sierra.py` — add `list_new_acquisitions` and `place_hold` endpoints, with configurable error injection.
- `datasette.yaml` (and `datasette-quadlet.yaml` after quadlet migration lands) — add a `hot_tickets` plugin-config block: `per_sub_match_cap`, `bootstrap_since`, `expiration_days` (default 14), `branches` (list of `{code, display_name}` entries).
- `CLAUDE.md` — add Hot Tickets to "What works" and "Project Structure."
- `README.md` — add a Hot Tickets section to the user-facing feature list.

### Unchanged

- Everything in `src/datasette_suggest_purchase/` and `src/suggest_a_bot/`. Hot Tickets registers as its own Datasette plugin entry point in `pyproject.toml`; Datasette discovers it independently with no edits to the existing plugin's route or hook registration.

---

## 9. Dependencies and sequencing

- **Depends on:** the quadlet migration (`docs/superpowers/plans/2026-05-08-quadlet-migration.md`) shipping first, since this design assumes the new deployment model. If quadlet migration is deferred, the two timers can run as user-level systemd timers against the venv directly, but the spec's quadlet-unit file paths need adjustment.
- **Does not depend on:** suggest-a-bot M4 (input refinement). Hot Tickets and M4 are independent tracks.
- **Future milestones unblocked by this spec:** M2 (semantic matching) plugs into `MatchingEngine` as another scorer. M3 (reading-history-derived subscriptions) plugs into `NewAcquisitionsSource` as another candidate source, plus a new subscription axis. M4 (curated stable) plugs into `NewAcquisitionsSource` as a filtering layer.

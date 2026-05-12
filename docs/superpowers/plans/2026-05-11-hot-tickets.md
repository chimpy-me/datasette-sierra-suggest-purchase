# Hot Tickets Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship the Hot Tickets MVP — a parallel Datasette plugin (`src/hot_tickets/`) that lets patrons subscribe to author/subject interests, stages matching new acquisitions in a per-patron queue, and places Sierra holds on 1-click confirm.

**Architecture:** New `hot_tickets` package alongside `suggest_a_bot`, registered as a sibling Datasette plugin via its own pyproject entry point. Four new tables (`hot_ticket_subscriptions`, `hot_ticket_matches`, `hot_ticket_runs`, `hot_ticket_events`) in the existing `suggest_purchase.db`. Two CLI dispatch modes (`--match` and `--expire`) driven by two independent systemd quadlet timers. Matching engine consumes a `NewAcquisitionsSource` interface; MVP ships a fake-Sierra-backed impl, leaving the real CHPL-Sierra adapter as a follow-on once spec §7 research lands.

**Tech Stack:** Python 3.11+, Datasette 1.x plugin APIs, SQLite (partial unique indexes), httpx, jinja2, pytest + pytest-asyncio, systemd quadlets (deferred — units are written but install is out of scope).

**Spec:** `docs/superpowers/specs/2026-05-11-hot-tickets-design.md`

**Dependencies:** The two quadlet timer units are written to disk per the spec, but installation depends on the quadlet migration (`docs/superpowers/plans/2026-05-08-quadlet-migration.md`) shipping. Until then, the CLI is invoked directly for dev/test. All other phases stand alone.

---

## Task 0: Pre-flight

**Files:** none (inspection only)

- [ ] **Step 1: Confirm branch + baseline tests**

```bash
git status -sb
.venv/bin/pytest tests/ -q 2>&1 | tail -3
```

Expected: branch `security-remediation-sprints`, pre-existing modifications listed in CLAUDE.md unrelated to this work. `335 passed`. Anything else — stash or commit before starting.

- [ ] **Step 2: Confirm Python + SQLite versions**

```bash
.venv/bin/python -c "import sys, sqlite3; print(sys.version, sqlite3.sqlite_version)"
```

Expected: Python ≥ 3.11, SQLite ≥ 3.24 (required for `INSERT ... ON CONFLICT DO NOTHING` and partial unique indexes). If SQLite < 3.24, stop and surface to the user before continuing.

---

## Task 1: Package skeleton + entry point

**Files:**
- Create: `src/hot_tickets/__init__.py`
- Create: `src/hot_tickets/__main__.py`
- Modify: `pyproject.toml`
- Test: `tests/unit/test_hot_tickets_package.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_hot_tickets_package.py`:

```python
"""Smoke tests for the hot_tickets package skeleton."""

import importlib


def test_package_importable():
    pkg = importlib.import_module("hot_tickets")
    assert pkg is not None


def test_main_module_importable():
    main = importlib.import_module("hot_tickets.__main__")
    assert hasattr(main, "main")


def test_datasette_entry_point_registered():
    from importlib.metadata import entry_points

    eps = entry_points(group="datasette")
    names = {ep.name for ep in eps}
    assert "hot-tickets" in names, f"hot-tickets entry point missing; got {names}"
```

- [ ] **Step 2: Run test — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_package.py -v
```

Expected: ModuleNotFoundError on `hot_tickets`.

- [ ] **Step 3: Create package skeleton**

Create `src/hot_tickets/__init__.py`:

```python
"""Hot Tickets — patron-driven standing subscriptions for Sierra holds.

Sibling Datasette plugin to datasette_suggest_purchase. See
docs/superpowers/specs/2026-05-11-hot-tickets-design.md for the design.
"""

__version__ = "0.1.0"
```

Create `src/hot_tickets/__main__.py`:

```python
"""Entry point for `python -m hot_tickets`."""

from hot_tickets.run import main


if __name__ == "__main__":
    main()
```

(`run.py` itself comes in Task 16; for now stub the main function so the import is satisfiable.)

Create `src/hot_tickets/run.py`:

```python
"""CLI entry point. Implemented in Task 16."""


def main() -> int:
    raise NotImplementedError("Implemented in Task 16")
```

- [ ] **Step 4: Register the entry point and wheel package**

Edit `pyproject.toml`. In `[project.entry-points.datasette]` add a line so the block reads:

```toml
[project.entry-points.datasette]
suggest-purchase = "datasette_suggest_purchase"
hot-tickets = "hot_tickets"
```

In `[tool.hatch.build.targets.wheel]` extend `packages`:

```toml
[tool.hatch.build.targets.wheel]
packages = ["src/datasette_suggest_purchase", "src/suggest_a_bot", "src/hot_tickets"]
```

- [ ] **Step 5: Re-install in editable mode so entry points refresh**

```bash
.venv/bin/uv pip install -e . 2>&1 | tail -5
```

Expected: build succeeds; the installed metadata picks up the new entry point.

- [ ] **Step 6: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_package.py -v
```

Expected: 3 passed.

- [ ] **Step 7: Commit**

```bash
git add src/hot_tickets/ tests/unit/test_hot_tickets_package.py pyproject.toml
git commit -m "feat(hot-tickets): package skeleton + datasette entry point"
```

---

## Task 2: Schema migration

**Files:**
- Create: `src/hot_tickets/migrations/__init__.py`
- Create: `src/hot_tickets/migrations/0007_hot_tickets_schema.sql`
- Modify: `src/datasette_suggest_purchase/migrations/__init__.py` (extend `run_migrations` to also scan the hot_tickets dir)
- Test: `tests/unit/test_hot_tickets_schema.py`

- [ ] **Step 1: Inspect how migrations actually run**

```bash
cat src/datasette_suggest_purchase/migrations/__init__.py
grep -n "run_migrations\|migrations" scripts/init_db.py tests/conftest.py
```

The canonical migration entry point is `run_migrations(db_file, verbose=False)` exposed from `datasette_suggest_purchase.migrations`. The tests' `db_path` fixture and `scripts/init_db.py` both call it. Hot Tickets migrations must hook into this same loader so a single `run_migrations()` call applies both packages' SQL files in numerical order across packages.

- [ ] **Step 2: Write the failing test**

Create `tests/unit/test_hot_tickets_schema.py`:

```python
"""Schema tests for the four hot_tickets tables."""

import sqlite3
from pathlib import Path

import pytest

from datasette_suggest_purchase.migrations import run_migrations


@pytest.fixture()
def fresh_db(tmp_path: Path) -> Path:
    db = tmp_path / "test_hot_tickets.db"
    run_migrations(db, verbose=False)
    return db


def _tables(db: Path) -> set[str]:
    with sqlite3.connect(db) as conn:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return {r[0] for r in rows}


def test_all_four_tables_exist(fresh_db: Path):
    tables = _tables(fresh_db)
    assert "hot_ticket_subscriptions" in tables
    assert "hot_ticket_matches" in tables
    assert "hot_ticket_runs" in tables
    assert "hot_ticket_events" in tables


def test_subscription_check_constraints(fresh_db: Path):
    with sqlite3.connect(fresh_db) as conn:
        # axis must be 'author' or 'subject'
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO hot_ticket_subscriptions "
                "(subscription_id, patron_record_id, axis, axis_value_raw, axis_value, "
                "format_code, created_ts) VALUES (?, ?, ?, ?, ?, ?, ?)",
                ("s1", 100001, "title", "x", "X", "book", "2026-05-11T00:00:00Z"),
            )
        # status must be one of three
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO hot_ticket_subscriptions "
                "(subscription_id, patron_record_id, axis, axis_value_raw, axis_value, "
                "format_code, status, created_ts) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("s2", 100001, "author", "x", "X", "book", "weird", "2026-05-11T00:00:00Z"),
            )


def test_match_dedup_is_partial_on_status(fresh_db: Path):
    """The unique dedup index excludes status='expired' rows."""
    with sqlite3.connect(fresh_db) as conn:
        # First, a subscription to FK against.
        conn.execute(
            "INSERT INTO hot_ticket_subscriptions "
            "(subscription_id, patron_record_id, axis, axis_value_raw, axis_value, "
            "format_code, created_ts) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("s1", 100001, "author", "King, Stephen", "KING, STEPHEN", "book",
             "2026-05-11T00:00:00Z"),
        )
        # Expired row for (patron 100001, bib b1)
        conn.execute(
            "INSERT INTO hot_ticket_matches "
            "(match_id, subscription_id, patron_record_id, bib_record_id, matched_ts, "
            " status, expires_ts) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("m1", "s1", 100001, "b1", "2026-04-01T00:00:00Z", "expired",
             "2026-04-15T00:00:00Z"),
        )
        # Pending row for the same (patron, bib) MUST be allowed (partial index).
        conn.execute(
            "INSERT INTO hot_ticket_matches "
            "(match_id, subscription_id, patron_record_id, bib_record_id, matched_ts, "
            " status, expires_ts) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("m2", "s1", 100001, "b1", "2026-05-11T00:00:00Z", "pending",
             "2026-05-25T00:00:00Z"),
        )
        # A second pending row MUST be rejected.
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO hot_ticket_matches "
                "(match_id, subscription_id, patron_record_id, bib_record_id, matched_ts, "
                " status, expires_ts) VALUES (?, ?, ?, ?, ?, ?, ?)",
                ("m3", "s1", 100001, "b1", "2026-05-11T00:01:00Z", "pending",
                 "2026-05-25T00:00:00Z"),
            )
```

- [ ] **Step 3: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_schema.py -v
```

Expected: `init_db.py` may succeed (it creates the existing tables) but the assertions fail because the new tables don't exist.

- [ ] **Step 4: Create the migration file**

Create `src/hot_tickets/migrations/__init__.py` (empty file — makes the dir a package for importlib).

Create `src/hot_tickets/migrations/0007_hot_tickets_schema.sql`:

```sql
-- Hot Tickets — schema migration 0007
-- Four tables for patron-driven standing subscriptions:
-- hot_ticket_subscriptions, hot_ticket_matches, hot_ticket_runs, hot_ticket_events.

CREATE TABLE hot_ticket_subscriptions (
    subscription_id    TEXT PRIMARY KEY,
    patron_record_id   INTEGER NOT NULL,
    axis               TEXT    NOT NULL,
    axis_value_raw     TEXT    NOT NULL,
    axis_value         TEXT    NOT NULL,
    format_code        TEXT    NOT NULL,
    branch_code        TEXT,
    status             TEXT    NOT NULL DEFAULT 'active',
    label              TEXT,
    created_ts         TEXT    NOT NULL,
    updated_ts         TEXT,
    CHECK (axis IN ('author', 'subject')),
    CHECK (status IN ('active', 'paused', 'deleted'))
);
CREATE INDEX idx_hot_ticket_subscriptions_patron
    ON hot_ticket_subscriptions(patron_record_id, status);

CREATE TABLE hot_ticket_matches (
    match_id           TEXT PRIMARY KEY,
    subscription_id    TEXT NOT NULL,
    patron_record_id   INTEGER NOT NULL,
    bib_record_id      TEXT NOT NULL,
    matched_ts         TEXT NOT NULL,
    bib_title          TEXT,
    bib_author         TEXT,
    bib_format         TEXT,
    bib_branch         TEXT,
    match_reason_json  TEXT,
    status             TEXT NOT NULL DEFAULT 'pending',
    confirmed_ts       TEXT,
    sierra_hold_id     TEXT,
    expires_ts         TEXT NOT NULL,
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
    status                  TEXT NOT NULL DEFAULT 'running',
    new_items_fetched       INTEGER DEFAULT 0,
    matches_created         INTEGER DEFAULT 0,
    errors                  INTEGER DEFAULT 0,
    sierra_high_watermark   TEXT,
    CHECK (status IN ('running', 'completed', 'error'))
);

CREATE TABLE hot_ticket_events (
    event_id          TEXT PRIMARY KEY,
    ts                TEXT NOT NULL,
    actor_id          TEXT NOT NULL,
    event_type        TEXT NOT NULL,
    subscription_id   TEXT,
    match_id          TEXT,
    payload_json      TEXT
);
CREATE INDEX idx_hot_ticket_events_ts ON hot_ticket_events(ts);
```

- [ ] **Step 5: Extend the migrations module to scan the hot_tickets dir**

Open `src/datasette_suggest_purchase/migrations/__init__.py`. Find the directory-scan it performs to discover `.sql` files. Add the hot_tickets dir as a second source.

Approach: instead of scanning a hardcoded directory, gather `.sql` files from **both** packages' `migrations/` directories, then sort by filename so `0001_…` through `0007_…` interleave correctly across packages.

Concrete edit (adapt to the actual shape of the existing function — the goal is gathering from both dirs):

```python
# At the top of the existing migrations module:
from pathlib import Path

_THIS_PKG = Path(__file__).parent
_HOT_TICKETS_PKG = (Path(__file__).parent.parent.parent / "hot_tickets" / "migrations").resolve()


def _collect_migration_files() -> list[Path]:
    files = list(_THIS_PKG.glob("*.sql"))
    if _HOT_TICKETS_PKG.exists():
        files.extend(_HOT_TICKETS_PKG.glob("*.sql"))
    return sorted(files, key=lambda p: p.name)
```

Then change the function that today reads a single `MIGRATIONS_DIR` glob to call `_collect_migration_files()` instead. Re-read the file before editing to match its actual call sites.

- [ ] **Step 6: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_schema.py -v
```

Expected: 3 passed.

- [ ] **Step 7: Run the full test suite to confirm no regression**

```bash
.venv/bin/pytest tests/ -q 2>&1 | tail -3
```

Expected: 335 + 3 + 3 (smoke + schema) = 341 passed. (Adjust expectation if the smoke tests from Task 1 count differently.)

- [ ] **Step 8: Commit**

```bash
git add src/hot_tickets/migrations/ \
        src/datasette_suggest_purchase/migrations/__init__.py \
        tests/unit/test_hot_tickets_schema.py
git commit -m "feat(hot-tickets): migration 0007 — four tables, partial dedup index"
```

---

## Task 3: Models — Enums and dataclasses

**Files:**
- Create: `src/hot_tickets/models.py` (Enums + dataclasses only in this task; DB ops in T4-T7)
- Test: `tests/unit/test_hot_tickets_models.py` (initial cases for dataclass shape)

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_hot_tickets_models.py`:

```python
"""Tests for hot_tickets models."""

from hot_tickets.models import (
    Match,
    MatchStatus,
    Run,
    RunStatus,
    Subscription,
    SubscriptionAxis,
    SubscriptionStatus,
)


def test_subscription_axis_values():
    assert SubscriptionAxis.AUTHOR == "author"
    assert SubscriptionAxis.SUBJECT == "subject"


def test_subscription_status_values():
    assert SubscriptionStatus.ACTIVE == "active"
    assert SubscriptionStatus.PAUSED == "paused"
    assert SubscriptionStatus.DELETED == "deleted"


def test_match_status_values():
    assert MatchStatus.PENDING == "pending"
    assert MatchStatus.CONFIRMED == "confirmed"
    assert MatchStatus.DISMISSED == "dismissed"
    assert MatchStatus.EXPIRED == "expired"


def test_run_status_values():
    assert RunStatus.RUNNING == "running"
    assert RunStatus.COMPLETED == "completed"
    assert RunStatus.ERROR == "error"


def test_subscription_dataclass_shape():
    sub = Subscription(
        subscription_id="s1",
        patron_record_id=100001,
        axis="author",
        axis_value_raw="Stephen King",
        axis_value="KING, STEPHEN",
        format_code="book",
        branch_code=None,
        status="active",
        label=None,
        created_ts="2026-05-11T00:00:00Z",
        updated_ts=None,
    )
    assert sub.axis_value_raw == "Stephen King"
    assert sub.axis_value == "KING, STEPHEN"


def test_match_dataclass_shape():
    m = Match(
        match_id="m1",
        subscription_id="s1",
        patron_record_id=100001,
        bib_record_id="b42",
        matched_ts="2026-05-11T00:00:00Z",
        bib_title="It",
        bib_author="King, Stephen",
        bib_format="book",
        bib_branch="main",
        match_reason_json='{"axis":"author"}',
        status="pending",
        confirmed_ts=None,
        sierra_hold_id=None,
        expires_ts="2026-05-25T00:00:00Z",
    )
    assert m.status == "pending"
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v
```

Expected: ModuleNotFoundError or ImportError on `hot_tickets.models`.

- [ ] **Step 3: Create models.py with Enums and dataclasses**

Create `src/hot_tickets/models.py`:

```python
"""Data models for hot_tickets — dataclasses and enums.

DB operations live alongside their domain object via free-function helpers in
this same module (added in tasks 4-7). Mirrors the suggest_a_bot pattern.
"""

from dataclasses import dataclass
from enum import Enum


class SubscriptionAxis(str, Enum):
    AUTHOR = "author"
    SUBJECT = "subject"


class SubscriptionStatus(str, Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    DELETED = "deleted"


class MatchStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    DISMISSED = "dismissed"
    EXPIRED = "expired"


class RunStatus(str, Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class Subscription:
    subscription_id: str
    patron_record_id: int
    axis: str
    axis_value_raw: str
    axis_value: str
    format_code: str
    branch_code: str | None
    status: str
    label: str | None
    created_ts: str
    updated_ts: str | None


@dataclass
class Match:
    match_id: str
    subscription_id: str
    patron_record_id: int
    bib_record_id: str
    matched_ts: str
    bib_title: str | None
    bib_author: str | None
    bib_format: str | None
    bib_branch: str | None
    match_reason_json: str | None
    status: str
    confirmed_ts: str | None
    sierra_hold_id: str | None
    expires_ts: str


@dataclass
class Run:
    run_id: str
    started_ts: str
    completed_ts: str | None
    status: str
    new_items_fetched: int
    matches_created: int
    errors: int
    sierra_high_watermark: str | None
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v
```

Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/models.py tests/unit/test_hot_tickets_models.py
git commit -m "feat(hot-tickets): models — enums + dataclasses"
```

---

## Task 4: Subscription DB ops

**Files:**
- Modify: `src/hot_tickets/models.py` (append)
- Modify: `tests/unit/test_hot_tickets_models.py` (extend)

- [ ] **Step 1: Write the failing tests**

Append to `tests/unit/test_hot_tickets_models.py`:

```python
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    db_path = tmp_path / "hot.db"
    subprocess.run(
        [sys.executable, "scripts/init_db.py", "--db", str(db_path)],
        check=True,
    )
    return db_path


def test_create_subscription_persists_row(db: Path):
    from hot_tickets.models import create_subscription, get_subscription

    sub_id = create_subscription(
        db,
        patron_record_id=100001,
        axis="author",
        axis_value_raw="Stephen King",
        axis_value="KING, STEPHEN",
        format_code="book",
        branch_code=None,
        label="King books",
    )
    assert sub_id  # uuid string
    sub = get_subscription(db, sub_id)
    assert sub is not None
    assert sub.patron_record_id == 100001
    assert sub.axis == "author"
    assert sub.axis_value == "KING, STEPHEN"
    assert sub.status == "active"


def test_list_subscriptions_filters_by_patron_and_status(db: Path):
    from hot_tickets.models import create_subscription, list_subscriptions

    sub1 = create_subscription(
        db, 100001, "author", "Stephen King", "KING, STEPHEN", "book", None, None
    )
    sub2 = create_subscription(
        db, 100001, "subject", "Cozy Mystery", "COZY MYSTERY", "audiobook", "main", None
    )
    create_subscription(  # different patron
        db, 200002, "author", "Sue Grafton", "GRAFTON, SUE", "book", None, None
    )

    rows = list_subscriptions(db, patron_record_id=100001)
    assert {r.subscription_id for r in rows} == {sub1, sub2}


def test_pause_resume_delete(db: Path):
    from hot_tickets.models import (
        create_subscription,
        get_subscription,
        update_subscription_status,
    )

    sub_id = create_subscription(
        db, 100001, "author", "Stephen King", "KING, STEPHEN", "book", None, None
    )
    update_subscription_status(db, sub_id, "paused")
    assert get_subscription(db, sub_id).status == "paused"  # type: ignore[union-attr]

    update_subscription_status(db, sub_id, "active")
    assert get_subscription(db, sub_id).status == "active"  # type: ignore[union-attr]

    update_subscription_status(db, sub_id, "deleted")
    assert get_subscription(db, sub_id).status == "deleted"  # type: ignore[union-attr]


def test_list_active_subscriptions_excludes_paused_and_deleted(db: Path):
    from hot_tickets.models import (
        create_subscription,
        list_active_subscriptions,
        update_subscription_status,
    )

    sub_active = create_subscription(
        db, 100001, "author", "Stephen King", "KING, STEPHEN", "book", None, None
    )
    sub_paused = create_subscription(
        db, 100001, "author", "Sue Grafton", "GRAFTON, SUE", "book", None, None
    )
    sub_deleted = create_subscription(
        db, 100001, "author", "Agatha Christie", "CHRISTIE, AGATHA", "book", None, None
    )
    update_subscription_status(db, sub_paused, "paused")
    update_subscription_status(db, sub_deleted, "deleted")

    ids = {r.subscription_id for r in list_active_subscriptions(db)}
    assert ids == {sub_active}
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v
```

Expected: ImportError on `create_subscription`, `list_subscriptions`, etc.

- [ ] **Step 3: Implement the helpers**

Append to `src/hot_tickets/models.py`:

```python
import secrets
import sqlite3
from datetime import UTC, datetime
from pathlib import Path


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _uuid() -> str:
    return secrets.token_hex(16)


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_subscription(
    db_path: Path,
    patron_record_id: int,
    axis: str,
    axis_value_raw: str,
    axis_value: str,
    format_code: str,
    branch_code: str | None,
    label: str | None,
) -> str:
    sub_id = _uuid()
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO hot_ticket_subscriptions
            (subscription_id, patron_record_id, axis, axis_value_raw, axis_value,
             format_code, branch_code, status, label, created_ts)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
            """,
            (sub_id, patron_record_id, axis, axis_value_raw, axis_value,
             format_code, branch_code, label, _now()),
        )
        conn.commit()
    return sub_id


def get_subscription(db_path: Path, subscription_id: str) -> Subscription | None:
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM hot_ticket_subscriptions WHERE subscription_id = ?",
            (subscription_id,),
        ).fetchone()
    return _row_to_subscription(row) if row else None


def list_subscriptions(
    db_path: Path,
    patron_record_id: int,
    include_deleted: bool = False,
) -> list[Subscription]:
    sql = "SELECT * FROM hot_ticket_subscriptions WHERE patron_record_id = ?"
    params: list = [patron_record_id]
    if not include_deleted:
        sql += " AND status != 'deleted'"
    sql += " ORDER BY created_ts DESC"
    with _connect(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_row_to_subscription(r) for r in rows]


def list_active_subscriptions(db_path: Path) -> list[Subscription]:
    """All active subscriptions across all patrons — used by the matcher."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM hot_ticket_subscriptions WHERE status = 'active'"
        ).fetchall()
    return [_row_to_subscription(r) for r in rows]


def update_subscription_status(
    db_path: Path,
    subscription_id: str,
    status: str,
) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            "UPDATE hot_ticket_subscriptions SET status = ?, updated_ts = ? "
            "WHERE subscription_id = ?",
            (status, _now(), subscription_id),
        )
        conn.commit()


def _row_to_subscription(row: sqlite3.Row) -> Subscription:
    return Subscription(
        subscription_id=row["subscription_id"],
        patron_record_id=row["patron_record_id"],
        axis=row["axis"],
        axis_value_raw=row["axis_value_raw"],
        axis_value=row["axis_value"],
        format_code=row["format_code"],
        branch_code=row["branch_code"],
        status=row["status"],
        label=row["label"],
        created_ts=row["created_ts"],
        updated_ts=row["updated_ts"],
    )
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v
```

Expected: 9 passed (5 from T3 + 4 new).

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/models.py tests/unit/test_hot_tickets_models.py
git commit -m "feat(hot-tickets): subscription DB ops"
```

---

## Task 5: Match DB ops with dedup

**Files:**
- Modify: `src/hot_tickets/models.py` (append)
- Modify: `tests/unit/test_hot_tickets_models.py` (extend)

- [ ] **Step 1: Write the failing tests**

Append to `tests/unit/test_hot_tickets_models.py`:

```python
def test_insert_match_first_time_succeeds(db: Path):
    from hot_tickets.models import create_subscription, insert_match_if_new

    sub_id = create_subscription(
        db, 100001, "author", "Stephen King", "KING, STEPHEN", "book", None, None
    )
    result = insert_match_if_new(
        db,
        subscription_id=sub_id,
        patron_record_id=100001,
        bib_record_id="b42",
        bib_title="It",
        bib_author="King, Stephen",
        bib_format="book",
        bib_branch="main",
        match_reason={"axis": "author", "axis_value": "KING, STEPHEN"},
        expiration_days=14,
    )
    assert result.created is True
    assert result.match_id is not None


def test_insert_match_dedups_against_pending(db: Path):
    from hot_tickets.models import create_subscription, insert_match_if_new

    sub_id = create_subscription(
        db, 100001, "author", "Stephen King", "KING, STEPHEN", "book", None, None
    )
    r1 = insert_match_if_new(
        db, sub_id, 100001, "b42", "It", "King, Stephen", "book", "main",
        {"axis": "author"}, 14,
    )
    r2 = insert_match_if_new(
        db, sub_id, 100001, "b42", "It", "King, Stephen", "book", "main",
        {"axis": "author"}, 14,
    )
    assert r1.created is True
    assert r2.created is False
    assert r2.match_id == r1.match_id


def test_insert_match_allowed_after_expiration(db: Path):
    """After an expired row exists, a new pending row for the same (patron, bib) is allowed."""
    from hot_tickets.models import (
        create_subscription,
        expire_pending_matches,
        insert_match_if_new,
    )

    sub_id = create_subscription(
        db, 100001, "author", "Stephen King", "KING, STEPHEN", "book", None, None
    )
    # Insert a pending match, then manually force expiry by setting expires_ts in past.
    r1 = insert_match_if_new(
        db, sub_id, 100001, "b42", "It", "King, Stephen", "book", "main",
        {"axis": "author"}, expiration_days=14,
    )
    with sqlite3.connect(db) as conn:
        conn.execute(
            "UPDATE hot_ticket_matches SET expires_ts = '2020-01-01T00:00:00Z' "
            "WHERE match_id = ?",
            (r1.match_id,),
        )
        conn.commit()
    expired_count = expire_pending_matches(db)
    assert expired_count == 1
    # Now a new pending row should be allowed for the same (patron, bib).
    r2 = insert_match_if_new(
        db, sub_id, 100001, "b42", "It", "King, Stephen", "book", "main",
        {"axis": "author"}, 14,
    )
    assert r2.created is True
    assert r2.match_id != r1.match_id


def test_confirm_match_sets_status_and_hold_id(db: Path):
    from hot_tickets.models import (
        confirm_match,
        create_subscription,
        get_match,
        insert_match_if_new,
    )

    sub_id = create_subscription(
        db, 100001, "author", "x", "X", "book", None, None
    )
    r = insert_match_if_new(
        db, sub_id, 100001, "b1", "T", "A", "book", "main", {}, 14,
    )
    confirm_match(db, r.match_id, sierra_hold_id="h-7")
    m = get_match(db, r.match_id)
    assert m.status == "confirmed"  # type: ignore[union-attr]
    assert m.sierra_hold_id == "h-7"  # type: ignore[union-attr]


def test_dismiss_match_sets_status(db: Path):
    from hot_tickets.models import (
        create_subscription,
        dismiss_match,
        get_match,
        insert_match_if_new,
    )

    sub_id = create_subscription(
        db, 100001, "author", "x", "X", "book", None, None
    )
    r = insert_match_if_new(
        db, sub_id, 100001, "b1", "T", "A", "book", "main", {}, 14,
    )
    dismiss_match(db, r.match_id)
    m = get_match(db, r.match_id)
    assert m.status == "dismissed"  # type: ignore[union-attr]


def test_list_pending_matches_for_patron(db: Path):
    from hot_tickets.models import (
        create_subscription,
        dismiss_match,
        insert_match_if_new,
        list_pending_matches,
    )

    sub_id = create_subscription(
        db, 100001, "author", "x", "X", "book", None, None
    )
    r1 = insert_match_if_new(db, sub_id, 100001, "b1", "T1", "A", "book", None, {}, 14)
    r2 = insert_match_if_new(db, sub_id, 100001, "b2", "T2", "A", "book", None, {}, 14)
    dismiss_match(db, r2.match_id)
    pending = list_pending_matches(db, patron_record_id=100001)
    assert {m.match_id for m in pending} == {r1.match_id}
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v -k match
```

Expected: ImportError on `insert_match_if_new` etc.

- [ ] **Step 3: Implement match ops**

Append to `src/hot_tickets/models.py`:

```python
import json
from dataclasses import dataclass as _dc
from datetime import timedelta


@_dc
class InsertMatchResult:
    match_id: str
    created: bool


def insert_match_if_new(
    db_path: Path,
    subscription_id: str,
    patron_record_id: int,
    bib_record_id: str,
    bib_title: str | None,
    bib_author: str | None,
    bib_format: str | None,
    bib_branch: str | None,
    match_reason: dict,
    expiration_days: int = 14,
) -> InsertMatchResult:
    """Insert a new match row; return (match_id, created=True) on insert,
    (existing match_id, created=False) on dedup hit.

    Dedup is on (patron_record_id, bib_record_id) where status != 'expired'.
    """
    now_dt = datetime.now(UTC)
    expires_at = (now_dt + timedelta(days=expiration_days)).isoformat()
    match_id = _uuid()
    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO hot_ticket_matches
            (match_id, subscription_id, patron_record_id, bib_record_id, matched_ts,
             bib_title, bib_author, bib_format, bib_branch, match_reason_json,
             status, expires_ts)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            ON CONFLICT DO NOTHING
            """,
            (match_id, subscription_id, patron_record_id, bib_record_id,
             now_dt.isoformat(), bib_title, bib_author, bib_format, bib_branch,
             json.dumps(match_reason), expires_at),
        )
        conn.commit()
        if cursor.rowcount == 1:
            return InsertMatchResult(match_id=match_id, created=True)
        # Dedup hit — find the existing row and return its id.
        existing = conn.execute(
            "SELECT match_id FROM hot_ticket_matches "
            "WHERE patron_record_id = ? AND bib_record_id = ? AND status != 'expired'",
            (patron_record_id, bib_record_id),
        ).fetchone()
        if existing is None:
            raise RuntimeError(
                "ON CONFLICT DO NOTHING fired but no matching row found — "
                "schema or partial-index drift."
            )
        return InsertMatchResult(match_id=existing["match_id"], created=False)


def get_match(db_path: Path, match_id: str) -> Match | None:
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM hot_ticket_matches WHERE match_id = ?", (match_id,)
        ).fetchone()
    return _row_to_match(row) if row else None


def list_pending_matches(db_path: Path, patron_record_id: int) -> list[Match]:
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM hot_ticket_matches "
            "WHERE patron_record_id = ? AND status = 'pending' "
            "ORDER BY matched_ts DESC",
            (patron_record_id,),
        ).fetchall()
    return [_row_to_match(r) for r in rows]


def list_recently_expired(
    db_path: Path, patron_record_id: int, days: int = 7
) -> list[Match]:
    cutoff = (datetime.now(UTC) - timedelta(days=days)).isoformat()
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM hot_ticket_matches "
            "WHERE patron_record_id = ? AND status = 'expired' AND expires_ts >= ? "
            "ORDER BY expires_ts DESC",
            (patron_record_id, cutoff),
        ).fetchall()
    return [_row_to_match(r) for r in rows]


def confirm_match(db_path: Path, match_id: str, sierra_hold_id: str) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            "UPDATE hot_ticket_matches SET status = 'confirmed', confirmed_ts = ?, "
            "sierra_hold_id = ? WHERE match_id = ?",
            (_now(), sierra_hold_id, match_id),
        )
        conn.commit()


def dismiss_match(db_path: Path, match_id: str) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            "UPDATE hot_ticket_matches SET status = 'dismissed' WHERE match_id = ?",
            (match_id,),
        )
        conn.commit()


def expire_pending_matches(db_path: Path) -> int:
    """Move pending rows past their expires_ts into status='expired'. Returns count."""
    with _connect(db_path) as conn:
        cursor = conn.execute(
            "UPDATE hot_ticket_matches SET status = 'expired' "
            "WHERE status = 'pending' AND expires_ts < ?",
            (_now(),),
        )
        conn.commit()
    return cursor.rowcount


def _row_to_match(row: sqlite3.Row) -> Match:
    return Match(
        match_id=row["match_id"],
        subscription_id=row["subscription_id"],
        patron_record_id=row["patron_record_id"],
        bib_record_id=row["bib_record_id"],
        matched_ts=row["matched_ts"],
        bib_title=row["bib_title"],
        bib_author=row["bib_author"],
        bib_format=row["bib_format"],
        bib_branch=row["bib_branch"],
        match_reason_json=row["match_reason_json"],
        status=row["status"],
        confirmed_ts=row["confirmed_ts"],
        sierra_hold_id=row["sierra_hold_id"],
        expires_ts=row["expires_ts"],
    )
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v
```

Expected: 15 passed.

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/models.py tests/unit/test_hot_tickets_models.py
git commit -m "feat(hot-tickets): match DB ops with partial-index dedup"
```

---

## Task 6: Run DB ops + watermark

**Files:**
- Modify: `src/hot_tickets/models.py` (append)
- Modify: `tests/unit/test_hot_tickets_models.py` (extend)

- [ ] **Step 1: Write the failing tests**

Append to `tests/unit/test_hot_tickets_models.py`:

```python
def test_open_run_creates_running_row(db: Path):
    from hot_tickets.models import get_run, open_run

    run_id = open_run(db)
    r = get_run(db, run_id)
    assert r.status == "running"  # type: ignore[union-attr]
    assert r.completed_ts is None  # type: ignore[union-attr]


def test_complete_run_sets_status_and_counts(db: Path):
    from hot_tickets.models import complete_run, get_run, open_run

    run_id = open_run(db)
    complete_run(
        db,
        run_id,
        new_items_fetched=42,
        matches_created=3,
        errors=0,
        sierra_high_watermark="2026-05-11T10:00:00Z",
    )
    r = get_run(db, run_id)
    assert r.status == "completed"  # type: ignore[union-attr]
    assert r.new_items_fetched == 42  # type: ignore[union-attr]
    assert r.matches_created == 3  # type: ignore[union-attr]
    assert r.sierra_high_watermark == "2026-05-11T10:00:00Z"  # type: ignore[union-attr]


def test_error_run_does_not_advance_watermark(db: Path):
    from hot_tickets.models import error_run, get_run, last_watermark, open_run

    run_id = open_run(db)
    error_run(db, run_id, partial_watermark="2026-05-11T10:00:00Z")
    r = get_run(db, run_id)
    assert r.status == "error"  # type: ignore[union-attr]
    # last_watermark consults only completed runs
    assert last_watermark(db) is None


def test_last_watermark_uses_max_completed(db: Path):
    from hot_tickets.models import complete_run, last_watermark, open_run

    r1 = open_run(db)
    complete_run(db, r1, 1, 0, 0, sierra_high_watermark="2026-05-10T00:00:00Z")
    r2 = open_run(db)
    complete_run(db, r2, 1, 0, 0, sierra_high_watermark="2026-05-11T00:00:00Z")
    assert last_watermark(db) == "2026-05-11T00:00:00Z"


def test_update_run_watermark_per_bib(db: Path):
    from hot_tickets.models import get_run, open_run, update_run_watermark

    run_id = open_run(db)
    update_run_watermark(db, run_id, "2026-05-11T10:30:00Z")
    r = get_run(db, run_id)
    assert r.sierra_high_watermark == "2026-05-11T10:30:00Z"  # type: ignore[union-attr]
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v -k run
```

Expected: ImportError on `open_run`, `complete_run`, etc.

- [ ] **Step 3: Implement run ops**

Append to `src/hot_tickets/models.py`:

```python
def open_run(db_path: Path) -> str:
    run_id = _uuid()
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO hot_ticket_runs (run_id, started_ts, status) VALUES (?, ?, 'running')",
            (run_id, _now()),
        )
        conn.commit()
    return run_id


def complete_run(
    db_path: Path,
    run_id: str,
    new_items_fetched: int,
    matches_created: int,
    errors: int,
    sierra_high_watermark: str | None,
) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            "UPDATE hot_ticket_runs SET status = 'completed', completed_ts = ?, "
            "new_items_fetched = ?, matches_created = ?, errors = ?, "
            "sierra_high_watermark = ? WHERE run_id = ?",
            (_now(), new_items_fetched, matches_created, errors,
             sierra_high_watermark, run_id),
        )
        conn.commit()


def error_run(db_path: Path, run_id: str, partial_watermark: str | None = None) -> None:
    """Mark a run errored. partial_watermark is recorded for diagnostics ONLY —
    last_watermark() ignores it."""
    with _connect(db_path) as conn:
        conn.execute(
            "UPDATE hot_ticket_runs SET status = 'error', completed_ts = ?, "
            "sierra_high_watermark = ? WHERE run_id = ?",
            (_now(), partial_watermark, run_id),
        )
        conn.commit()


def update_run_watermark(db_path: Path, run_id: str, watermark: str) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            "UPDATE hot_ticket_runs SET sierra_high_watermark = ? WHERE run_id = ?",
            (watermark, run_id),
        )
        conn.commit()


def get_run(db_path: Path, run_id: str) -> Run | None:
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM hot_ticket_runs WHERE run_id = ?", (run_id,)
        ).fetchone()
    if row is None:
        return None
    return Run(
        run_id=row["run_id"],
        started_ts=row["started_ts"],
        completed_ts=row["completed_ts"],
        status=row["status"],
        new_items_fetched=row["new_items_fetched"] or 0,
        matches_created=row["matches_created"] or 0,
        errors=row["errors"] or 0,
        sierra_high_watermark=row["sierra_high_watermark"],
    )


def last_watermark(db_path: Path) -> str | None:
    """Highest sierra_high_watermark across COMPLETED runs only."""
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT MAX(sierra_high_watermark) AS w FROM hot_ticket_runs "
            "WHERE status = 'completed'"
        ).fetchone()
    return row["w"] if row else None
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v
```

Expected: 20 passed.

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/models.py tests/unit/test_hot_tickets_models.py
git commit -m "feat(hot-tickets): run DB ops + watermark"
```

---

## Task 7: Event emission helper

**Files:**
- Modify: `src/hot_tickets/models.py` (append)
- Modify: `tests/unit/test_hot_tickets_models.py` (extend)

- [ ] **Step 1: Write the failing tests**

Append to `tests/unit/test_hot_tickets_models.py`:

```python
def test_record_event_persists_row(db: Path):
    from hot_tickets.models import list_events, record_event

    record_event(
        db,
        actor_id="patron:100001",
        event_type="sub_created",
        subscription_id="s1",
        payload={"axis": "author"},
    )
    events = list_events(db)
    assert len(events) == 1
    assert events[0]["actor_id"] == "patron:100001"
    assert events[0]["event_type"] == "sub_created"


def test_record_event_with_match_id(db: Path):
    from hot_tickets.models import list_events, record_event

    record_event(
        db,
        actor_id="system:matcher",
        event_type="match_created",
        match_id="m1",
        payload=None,
    )
    events = list_events(db)
    assert events[0]["match_id"] == "m1"
    assert events[0]["payload_json"] is None
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v -k event
```

Expected: ImportError on `record_event`.

- [ ] **Step 3: Implement event ops**

Append to `src/hot_tickets/models.py`:

```python
def record_event(
    db_path: Path,
    actor_id: str,
    event_type: str,
    subscription_id: str | None = None,
    match_id: str | None = None,
    payload: dict | None = None,
) -> str:
    event_id = _uuid()
    payload_json = json.dumps(payload) if payload is not None else None
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO hot_ticket_events "
            "(event_id, ts, actor_id, event_type, subscription_id, match_id, payload_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (event_id, _now(), actor_id, event_type, subscription_id, match_id,
             payload_json),
        )
        conn.commit()
    return event_id


def list_events(db_path: Path, limit: int = 1000) -> list[dict]:
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM hot_ticket_events ORDER BY ts DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v
```

Expected: 22 passed.

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/models.py tests/unit/test_hot_tickets_models.py
git commit -m "feat(hot-tickets): event emission helper"
```

---

## Task 8: `normalize.py`

**Files:**
- Create: `src/hot_tickets/normalize.py`
- Test: `tests/unit/test_hot_tickets_normalize.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/unit/test_hot_tickets_normalize.py`:

```python
"""Tests for hot_tickets.normalize."""

import pytest

from hot_tickets.normalize import normalize_author, normalize_subject


class TestNormalizeAuthor:
    @pytest.mark.parametrize(
        "raw, expected",
        [
            # Already in last-first form
            ("King, Stephen", "KING, STEPHEN"),
            ("king, stephen", "KING, STEPHEN"),
            # First-last → flipped to last-first
            ("Stephen King", "KING, STEPHEN"),
            # Initials with periods
            ("J. K. Rowling", "ROWLING, J. K."),
            # Diacritics — preserved but uppercased; simple impl treats last
            # token as the surname so 'García Márquez' splits as ('Márquez',
            # 'Gabriel García'). Multi-word surnames + particles ('de la',
            # 'von', etc.) are explicit out-of-scope for MVP (see spec §7.2).
            ("Gabriel García Márquez", "MÁRQUEZ, GABRIEL GARCÍA"),
            # Single name (Plato, Madonna, etc.) — kept as-is
            ("Plato", "PLATO"),
            # Extra whitespace
            ("  Stephen   King  ", "KING, STEPHEN"),
        ],
    )
    def test_round_trip(self, raw: str, expected: str):
        assert normalize_author(raw) == expected

    def test_empty_string_raises(self):
        with pytest.raises(ValueError):
            normalize_author("")


class TestNormalizeSubject:
    @pytest.mark.parametrize(
        "raw, expected",
        [
            ("Cozy mysteries", "COZY MYSTERIES"),
            ("cozy mysteries", "COZY MYSTERIES"),
            # Strip trailing period (LCSH convention)
            ("Cozy mysteries.", "COZY MYSTERIES"),
            # Punctuation in heading preserved
            ("Mystery, Detective, and Crime Stories", "MYSTERY, DETECTIVE, AND CRIME STORIES"),
            # Extra whitespace
            ("  cozy   mysteries  ", "COZY MYSTERIES"),
        ],
    )
    def test_round_trip(self, raw: str, expected: str):
        assert normalize_subject(raw) == expected

    def test_empty_string_raises(self):
        with pytest.raises(ValueError):
            normalize_subject("")
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_normalize.py -v
```

Expected: ImportError on `hot_tickets.normalize`.

- [ ] **Step 3: Implement normalize.py**

Create `src/hot_tickets/normalize.py`:

```python
"""Author and subject canonicalization for Hot Tickets matching.

These produce match keys — the goal is "the same author typed two ways
produces the same key." The keys are NOT meant to be displayed to patrons
(use axis_value_raw for that). Real-Sierra implementation may need a more
elaborate normalizer once §7.2 of the spec resolves.
"""

import re


_WHITESPACE = re.compile(r"\s+")


def _collapse_ws(s: str) -> str:
    return _WHITESPACE.sub(" ", s).strip()


def normalize_author(raw: str) -> str:
    """Return the canonical match key for an author name.

    Convention: Sierra-style 'LAST, FIRST' uppercase. Single-name authors
    are kept as a single uppercase token.
    """
    s = _collapse_ws(raw)
    if not s:
        raise ValueError("author cannot be empty")
    if "," in s:
        # Already last-first; just normalize case + spacing.
        last, _, rest = s.partition(",")
        return f"{last.strip().upper()}, {_collapse_ws(rest).upper()}"
    tokens = s.split(" ")
    if len(tokens) == 1:
        return tokens[0].upper()
    last = tokens[-1]
    first = " ".join(tokens[:-1])
    return f"{last.upper()}, {first.upper()}"


def normalize_subject(raw: str) -> str:
    """Return the canonical match key for a subject heading.

    LCSH convention: uppercase, trailing period stripped, whitespace collapsed.
    Internal punctuation (commas, semicolons) preserved verbatim.
    """
    s = _collapse_ws(raw)
    if not s:
        raise ValueError("subject cannot be empty")
    if s.endswith("."):
        s = s[:-1].rstrip()
    return s.upper()
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_normalize.py -v
```

Expected: all parametrized cases pass.

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/normalize.py tests/unit/test_hot_tickets_normalize.py
git commit -m "feat(hot-tickets): author/subject canonicalization"
```

---

## Task 9: `formats.py`

**Files:**
- Create: `src/hot_tickets/formats.py`
- Test: `tests/unit/test_hot_tickets_formats.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/unit/test_hot_tickets_formats.py`:

```python
"""Tests for hot_tickets.formats."""

import pytest

from hot_tickets.formats import (
    FORMAT_CHOICES,
    is_valid_format,
    sierra_material_to_format,
)


def test_format_choices_includes_expected_codes():
    codes = {code for code, _label in FORMAT_CHOICES}
    assert {"book", "audiobook", "large_print", "dvd", "bluray", "music",
            "ebook", "eaudio"}.issubset(codes)


def test_is_valid_format():
    assert is_valid_format("book") is True
    assert is_valid_format("not-a-format") is False


@pytest.mark.parametrize(
    "sierra_code, expected",
    [
        ("a", "book"),
        ("i", "audiobook"),
        ("p", "music"),
        ("v", "dvd"),
        # Unknown codes map to None (treated as 'unknown'/no match)
        ("z", None),
    ],
)
def test_sierra_material_to_format(sierra_code: str, expected: str | None):
    assert sierra_material_to_format(sierra_code) == expected
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_formats.py -v
```

Expected: ImportError.

- [ ] **Step 3: Implement formats.py**

Create `src/hot_tickets/formats.py`:

```python
"""Format codes for Hot Tickets — UI choices and Sierra materialType mapping.

The Sierra-side mapping (`SIERRA_MATERIAL_MAP`) is a *placeholder* — CHPL's
actual materialType codes must replace these per spec §7.3 before the
real-Sierra implementation is trustworthy. Codes here are common Sierra
defaults and good enough for fake-Sierra-backed dev/test.
"""

# Stable codes used in the DB and on the wire.
FORMAT_CHOICES: list[tuple[str, str]] = [
    ("book", "Book"),
    ("audiobook", "Audiobook"),
    ("large_print", "Large Print"),
    ("dvd", "DVD"),
    ("bluray", "Blu-ray"),
    ("music", "Music CD"),
    ("ebook", "eBook"),
    ("eaudio", "eAudio"),
]

_VALID_FORMATS = {code for code, _ in FORMAT_CHOICES}


def is_valid_format(code: str) -> bool:
    return code in _VALID_FORMATS


# Sierra materialType.code → our format code. PLACEHOLDER; replace per §7.3.
SIERRA_MATERIAL_MAP: dict[str, str] = {
    "a": "book",
    "i": "audiobook",
    "l": "large_print",
    "v": "dvd",
    "b": "bluray",
    "p": "music",
    "e": "ebook",
    "n": "eaudio",
}


def sierra_material_to_format(sierra_code: str) -> str | None:
    """Map Sierra materialType.code to our internal format code, or None if unknown."""
    return SIERRA_MATERIAL_MAP.get(sierra_code)
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_formats.py -v
```

Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/formats.py tests/unit/test_hot_tickets_formats.py
git commit -m "feat(hot-tickets): format codes + Sierra materialType placeholder mapping"
```

---

## Task 10: SierraClient extensions + fake-Sierra endpoints

**Files:**
- Create: `src/hot_tickets/sierra_ext.py`
- Modify: `scripts/fake_sierra.py`
- Modify: `tests/conftest.py` (add `fake_sierra_server` / `fake_sierra_base` fixtures)
- Test: `tests/unit/test_hot_tickets_sierra_ext.py`

- [ ] **Step 1: Read the existing SierraClient and fake_sierra**

```bash
sed -n '50,200p' src/datasette_suggest_purchase/plugin.py | head -80
wc -l scripts/fake_sierra.py
grep -n "fake_sierra\|http://fake-sierra" tests/ -r | head -10
```

Read enough of each to understand the auth flow, base URL convention, and fixture structure. The existing tests reference `http://fake-sierra:9009/iii/sierra-api` — a non-resolvable hostname that signals HTTP-mocking somewhere. Hot Tickets integration tests will instead start the real `scripts/fake_sierra.py` in a subprocess (matching the spec's "fake-Sierra-backed for end-to-end" approach), so a new fixture is needed.

- [ ] **Step 1a: Add the fake-Sierra fixtures to conftest.py**

Append to `tests/conftest.py`:

```python
import socket
import subprocess
import sys
import time
from collections.abc import Iterator


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def fake_sierra_server() -> Iterator[str]:
    """Start scripts/fake_sierra.py in a subprocess on a free port; yield the base URL.

    Used by hot_tickets tests that need a live (not mocked) Sierra surface,
    notably the matcher pipeline and confirm-route error tests.
    """
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "scripts/fake_sierra.py", "--port", str(port)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    base = f"http://127.0.0.1:{port}/iii/sierra-api"
    # Wait up to 5s for the server to respond.
    import httpx

    deadline = time.time() + 5.0
    while time.time() < deadline:
        try:
            httpx.get(f"http://127.0.0.1:{port}/", timeout=0.5)
            break
        except Exception:  # noqa: BLE001
            time.sleep(0.05)
    else:
        proc.terminate()
        proc.wait(timeout=2)
        raise RuntimeError("fake_sierra did not become ready within 5s")
    try:
        yield base
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture()
def fake_sierra_base(fake_sierra_server: str) -> str:
    """Alias yielding just the base URL; nicer to read in test signatures."""
    return fake_sierra_server


@pytest.fixture()
def live_datasette(db_path, fake_sierra_base):
    """Datasette instance configured to talk to the real fake_sierra subprocess.

    Use this (instead of the baseline `datasette` fixture) for integration tests
    that hit `/suggest-purchase/login` or any route that goes through Sierra —
    the baseline `datasette` fixture's URL points at the non-resolvable host
    `fake-sierra` and works only when callers mock httpx.

    Hot Tickets integration tests (T17-T23) that exercise patron login or
    `/hot-tickets/matches/<id>/confirm` should request `live_datasette`.
    """
    db_name = db_path.stem
    return Datasette(
        [str(db_path)],
        config={
            "databases": {
                db_name: {
                    "allow": {"principal_type": "staff"},
                    "tables": {
                        "purchase_requests": {"allow": {"principal_type": "staff"}},
                    },
                },
            },
            "plugins": {
                "datasette-suggest-purchase": {
                    "sierra_api_base": fake_sierra_base,
                    "sierra_client_key": "fake_key",
                    "sierra_client_secret": "fake_secret",
                    "suggest_db_path": str(db_path),
                },
                "hot-tickets": {
                    "per_sub_match_cap": 10,
                    "bootstrap_since": "2026-01-01T00:00:00Z",
                    "expiration_days": 14,
                    "branches": [{"code": "main", "display_name": "Main"}],
                },
            },
        },
    )
```

If `scripts/fake_sierra.py` doesn't accept a `--port` flag yet, add it as part of this task — argparse `--port` with default 9009.

**Convention for the rest of the plan:** integration tests that exercise patron login or any Sierra-calling route MUST take `live_datasette` as their fixture parameter (not `datasette`). The handful of patron-route tests in Tasks 18-22 below assume this — adjust their signatures from `datasette` → `live_datasette` when running them if they fail with httpx connection errors against `http://fake-sierra:9009`.

- [ ] **Step 2: Write the failing tests**

Create `tests/unit/test_hot_tickets_sierra_ext.py`:

```python
"""Tests for SierraClient extensions: list_new_acquisitions + place_hold."""

import pytest

from datasette_suggest_purchase.plugin import SierraClient
from hot_tickets.sierra_ext import (
    DuplicateHold,
    HoldLimitReached,
    NewAcquisitionsPage,
    NoItemsAvailable,
    PlaceHoldResult,
    list_new_acquisitions,
    place_hold,
)


@pytest.fixture()
def fake_sierra_base(fake_sierra_server) -> str:
    """`fake_sierra_server` fixture starts scripts/fake_sierra.py on a free port
    and yields its base URL. The existing tests should already provide this fixture;
    if not, look in tests/conftest.py and copy the pattern."""
    return fake_sierra_server


@pytest.fixture()
async def client(fake_sierra_base: str) -> SierraClient:
    return SierraClient(fake_sierra_base, "fake_key", "fake_secret")


async def test_list_new_acquisitions_returns_page(client: SierraClient):
    page = await list_new_acquisitions(client, since="2026-01-01T00:00:00Z", limit=10)
    assert isinstance(page, NewAcquisitionsPage)
    # Fake sierra ships at least one seeded bib with createdDate after 2026-01-01.
    assert len(page.bibs) >= 1
    for bib in page.bibs:
        assert "id" in bib
        assert "createdDate" in bib


async def test_place_hold_success(client: SierraClient):
    result = await place_hold(
        client,
        patron_record_id=100001,
        bib_record_id="b-seed-1",
        pickup_location_code=None,
    )
    assert isinstance(result, PlaceHoldResult)
    assert result.sierra_hold_id


async def test_place_hold_duplicate_raises(client: SierraClient):
    # The fake sierra fixture marks bib b-dup as already-held for patron 100001.
    with pytest.raises(DuplicateHold):
        await place_hold(client, 100001, "b-dup", None)


async def test_place_hold_limit_reached_raises(client: SierraClient):
    with pytest.raises(HoldLimitReached):
        await place_hold(client, 100001, "b-hold-limit", None)


async def test_place_hold_no_items_raises(client: SierraClient):
    with pytest.raises(NoItemsAvailable):
        await place_hold(client, 100001, "b-no-items", None)
```

- [ ] **Step 3: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_sierra_ext.py -v
```

Expected: ImportError on `hot_tickets.sierra_ext`.

- [ ] **Step 4: Implement sierra_ext.py**

Create `src/hot_tickets/sierra_ext.py`:

```python
"""SierraClient extensions for Hot Tickets.

Implemented as free functions taking the existing SierraClient so we don't
have to subclass it. If/when these methods become first-class on SierraClient
itself (worth doing once their shape stabilizes), they can move there with no
caller changes.
"""

from dataclasses import dataclass
from typing import Any


class SierraHoldError(Exception):
    """Base class for typed hold-placement errors."""


class HoldLimitReached(SierraHoldError):
    pass


class DuplicateHold(SierraHoldError):
    pass


class NoItemsAvailable(SierraHoldError):
    pass


class SierraUnavailable(SierraHoldError):
    pass


@dataclass
class NewAcquisitionsPage:
    bibs: list[dict[str, Any]]
    next_cursor: str | None


@dataclass
class PlaceHoldResult:
    sierra_hold_id: str


async def list_new_acquisitions(
    client,
    since: str,
    limit: int = 50,
    cursor: str | None = None,
) -> NewAcquisitionsPage:
    """Page of bibs created at or after `since` (ISO timestamp).

    Returns NewAcquisitionsPage with bibs ordered by createdDate ascending.
    """
    params = {"createdDate": f"[{since},]", "limit": str(limit),
              "fields": "id,title,author,materialType,locations,publishYear,"
                        "subjects,createdDate"}
    if cursor:
        params["cursor"] = cursor
    token = await client._get_token()  # reuse existing auth path
    response = await client._request_json(
        method="GET",
        path="/v6/bibs",
        params=params,
        token=token,
    )
    return NewAcquisitionsPage(
        bibs=response.get("entries", []),
        next_cursor=response.get("nextCursor"),
    )


async def place_hold(
    client,
    patron_record_id: int,
    bib_record_id: str,
    pickup_location_code: str | None = None,
) -> PlaceHoldResult:
    """Place a bib-level hold. Pickup defaults to patron's home_library.

    Raises HoldLimitReached / DuplicateHold / NoItemsAvailable / SierraUnavailable
    on the corresponding Sierra errors.
    """
    body: dict[str, Any] = {
        "recordType": "bib",
        "recordNumber": bib_record_id,
    }
    if pickup_location_code is not None:
        body["pickupLocation"] = pickup_location_code
    token = await client._get_token()
    try:
        response = await client._request_json(
            method="POST",
            path=f"/v6/patrons/{patron_record_id}/holds/requests",
            json_body=body,
            token=token,
        )
    except Exception as exc:
        raise _classify_hold_error(exc) from exc
    return PlaceHoldResult(sierra_hold_id=response["id"])


def _classify_hold_error(exc: Exception) -> SierraHoldError:
    """Map opaque Sierra errors to our typed hierarchy.

    Sierra returns structured error responses; the exact codes are §7.6
    research items. For now we sniff the message text — this is intentionally
    fragile and must be revisited once we have real Sierra error fixtures.
    """
    msg = str(exc).lower()
    if "hold limit" in msg or "too many holds" in msg:
        return HoldLimitReached(str(exc))
    if "already" in msg and "hold" in msg:
        return DuplicateHold(str(exc))
    if "no items" in msg or "no available" in msg:
        return NoItemsAvailable(str(exc))
    return SierraUnavailable(str(exc))
```

**Note on `_request_json`:** the existing `SierraClient` in `src/datasette_suggest_purchase/plugin.py` may not yet expose a generic JSON-request helper. If it doesn't, add one as part of this task. Concretely, near the existing `_get_token` method, add:

```python
# Inside SierraClient in src/datasette_suggest_purchase/plugin.py
async def _request_json(
    self,
    method: str,
    path: str,
    *,
    params: dict | None = None,
    json_body: dict | None = None,
    token: str | None = None,
) -> dict:
    if token is None:
        token = await self._get_token()
    url = f"{self.base_url}{path}"
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=30.0) as http:
        resp = await http.request(method, url, params=params, json=json_body, headers=headers)
        resp.raise_for_status()
        return resp.json()
```

Only add this helper if it's not already present — search for `_request_json` first.

- [ ] **Step 5: Extend fake_sierra.py**

Read `scripts/fake_sierra.py` to understand its routing. Then add:

```python
# Near the existing route map / handler, add seed bibs:
NEW_ACQUISITIONS = [
    {
        "id": "b-seed-1",
        "title": "It",
        "author": "King, Stephen",
        "materialType": {"code": "a", "value": "Book"},
        "locations": [{"code": "main", "name": "Main"}],
        "publishYear": 2024,
        "subjects": ["Horror fiction."],
        "createdDate": "2026-02-01T00:00:00Z",
    },
    # ... add 4-5 more covering different formats/subjects for the matcher tests
]

# Bibs that trigger error responses on place_hold:
HOLD_ERROR_BIBS = {
    "b-dup": ("duplicate", "Patron already holds this bib"),
    "b-hold-limit": ("limit", "Hold limit reached"),
    "b-no-items": ("no_items", "No items available to fill hold"),
}


# Route handler — GET /iii/sierra-api/v6/bibs
def handle_list_bibs(query: dict) -> dict:
    since = query.get("createdDate", "[1900-01-01T00:00:00Z,]")
    # Parse the "[since,]" form.
    cutoff = since.strip("[]").rstrip(",")
    bibs = [b for b in NEW_ACQUISITIONS if b["createdDate"] >= cutoff]
    limit = int(query.get("limit", "50"))
    return {"entries": bibs[:limit], "nextCursor": None}


# Route handler — POST /iii/sierra-api/v6/patrons/{id}/holds/requests
def handle_place_hold(patron_id: str, body: dict) -> tuple[int, dict]:
    bib_id = body.get("recordNumber")
    if bib_id in HOLD_ERROR_BIBS:
        _kind, msg = HOLD_ERROR_BIBS[bib_id]
        return 400, {"error": msg}
    return 200, {"id": f"hold-{patron_id}-{bib_id}"}
```

Wire these into whatever routing mechanism `fake_sierra.py` uses (http.server handler dispatch, FastAPI routes, etc. — match what's already there).

- [ ] **Step 6: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_sierra_ext.py -v
```

Expected: 5 passed.

- [ ] **Step 7: Commit**

```bash
git add src/hot_tickets/sierra_ext.py src/datasette_suggest_purchase/plugin.py \
        scripts/fake_sierra.py tests/unit/test_hot_tickets_sierra_ext.py
git commit -m "feat(hot-tickets): SierraClient new-acq + place-hold + fake-Sierra fixtures"
```

---

## Task 11: NewAcquisitionsSource interface + Fake impl

**Files:**
- Modify: `src/hot_tickets/sierra_ext.py` (append) — sources live here since they wrap the client calls
- Test: extend `tests/unit/test_hot_tickets_sierra_ext.py`

- [ ] **Step 1: Write the failing tests**

Append to `tests/unit/test_hot_tickets_sierra_ext.py`:

```python
async def test_fake_source_fetch_since(fake_sierra_base: str):
    from hot_tickets.sierra_ext import FakeSierraNewAcquisitionsSource

    src = FakeSierraNewAcquisitionsSource(base_url=fake_sierra_base,
                                          client_key="fake_key",
                                          client_secret="fake_secret")
    bibs = [b async for b in src.fetch_since("2026-01-01T00:00:00Z")]
    assert len(bibs) >= 1


async def test_fake_source_yields_in_ascending_created_date(fake_sierra_base: str):
    from hot_tickets.sierra_ext import FakeSierraNewAcquisitionsSource

    src = FakeSierraNewAcquisitionsSource(fake_sierra_base, "fake_key", "fake_secret")
    bibs = [b async for b in src.fetch_since("2026-01-01T00:00:00Z")]
    dates = [b["createdDate"] for b in bibs]
    assert dates == sorted(dates)
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_sierra_ext.py -v -k fake_source
```

- [ ] **Step 3: Implement the source**

Append to `src/hot_tickets/sierra_ext.py`:

```python
from typing import AsyncIterator, Protocol


class NewAcquisitionsSource(Protocol):
    """Async iterator of newly acquired bibs since a watermark.

    Implementations:
      - FakeSierraNewAcquisitionsSource — talks to scripts/fake_sierra.py
      - SierraNewAcquisitionsSource (future) — talks to CHPL's real Sierra; see §7.1
    """

    def fetch_since(self, since: str) -> AsyncIterator[dict]:
        ...


class FakeSierraNewAcquisitionsSource:
    """Pages through fake_sierra.py's /v6/bibs endpoint, yielding bibs in
    ascending createdDate order. Re-creates a fresh SierraClient per fetch
    to avoid token reuse across event loops in tests."""

    def __init__(self, base_url: str, client_key: str, client_secret: str,
                 page_size: int = 50):
        self.base_url = base_url
        self.client_key = client_key
        self.client_secret = client_secret
        self.page_size = page_size

    async def fetch_since(self, since: str) -> AsyncIterator[dict]:
        from datasette_suggest_purchase.plugin import SierraClient

        client = SierraClient(self.base_url, self.client_key, self.client_secret)
        cursor: str | None = None
        while True:
            page = await list_new_acquisitions(client, since, self.page_size, cursor)
            for bib in sorted(page.bibs, key=lambda b: b["createdDate"]):
                yield bib
            if page.next_cursor is None:
                break
            cursor = page.next_cursor
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_sierra_ext.py -v
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/sierra_ext.py tests/unit/test_hot_tickets_sierra_ext.py
git commit -m "feat(hot-tickets): NewAcquisitionsSource protocol + Fake impl"
```

---

## Task 12: MatchingEngine

**Files:**
- Create: `src/hot_tickets/matcher.py` (engine only in this task; persister + pipeline in T13-T14)
- Test: `tests/unit/test_hot_tickets_matcher_engine.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/unit/test_hot_tickets_matcher_engine.py`:

```python
"""Tests for hot_tickets.matcher.MatchingEngine — (sub, bib) → bool."""

import pytest

from hot_tickets.matcher import MatchingEngine, MatchResult
from hot_tickets.models import Subscription


def _sub(axis="author", axis_value="KING, STEPHEN", format_code="book",
         branch_code=None) -> Subscription:
    return Subscription(
        subscription_id="s1",
        patron_record_id=100001,
        axis=axis,
        axis_value_raw="raw",
        axis_value=axis_value,
        format_code=format_code,
        branch_code=branch_code,
        status="active",
        label=None,
        created_ts="2026-05-11T00:00:00Z",
        updated_ts=None,
    )


def _bib(author="King, Stephen", subjects=("Horror fiction",),
         material_code="a", location="main") -> dict:
    return {
        "id": "b1",
        "title": "It",
        "author": author,
        "materialType": {"code": material_code, "value": "Book"},
        "locations": [{"code": location, "name": location.title()}],
        "subjects": list(subjects),
        "createdDate": "2026-05-11T00:00:00Z",
    }


@pytest.fixture()
def engine() -> MatchingEngine:
    return MatchingEngine()


class TestAuthorAxis:
    def test_author_match_succeeds(self, engine):
        result = engine.match(_sub(axis="author"), _bib())
        assert result.matched is True

    def test_author_mismatch_fails(self, engine):
        result = engine.match(_sub(axis="author"), _bib(author="Christie, Agatha"))
        assert result.matched is False

    def test_author_first_last_normalization(self, engine):
        """Sub stored 'KING, STEPHEN' must match bib with bare 'Stephen King'."""
        result = engine.match(_sub(axis="author"), _bib(author="Stephen King"))
        assert result.matched is True


class TestSubjectAxis:
    def test_subject_match_succeeds(self, engine):
        sub = _sub(axis="subject", axis_value="HORROR FICTION")
        result = engine.match(sub, _bib())
        assert result.matched is True

    def test_subject_with_trailing_period_in_bib_still_matches(self, engine):
        sub = _sub(axis="subject", axis_value="HORROR FICTION")
        result = engine.match(sub, _bib(subjects=("Horror fiction.",)))
        assert result.matched is True

    def test_subject_mismatch_fails(self, engine):
        sub = _sub(axis="subject", axis_value="COZY MYSTERIES")
        result = engine.match(sub, _bib())
        assert result.matched is False


class TestFormatFilter:
    def test_format_match_passes(self, engine):
        # materialType.code 'a' → 'book'
        result = engine.match(_sub(format_code="book"), _bib(material_code="a"))
        assert result.matched is True

    def test_format_mismatch_fails(self, engine):
        result = engine.match(_sub(format_code="dvd"), _bib(material_code="a"))
        assert result.matched is False


class TestBranchFilter:
    def test_none_branch_matches_any(self, engine):
        result = engine.match(_sub(branch_code=None), _bib(location="avondale"))
        assert result.matched is True

    def test_specific_branch_must_match(self, engine):
        result = engine.match(_sub(branch_code="main"), _bib(location="main"))
        assert result.matched is True

    def test_specific_branch_mismatch_fails(self, engine):
        result = engine.match(_sub(branch_code="main"), _bib(location="avondale"))
        assert result.matched is False


def test_match_result_carries_reason(engine):
    result = engine.match(_sub(axis="author"), _bib())
    assert isinstance(result, MatchResult)
    assert result.reason["axis"] == "author"
    assert result.reason["axis_value"] == "KING, STEPHEN"
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_matcher_engine.py -v
```

- [ ] **Step 3: Implement MatchingEngine**

Create `src/hot_tickets/matcher.py`:

```python
"""Hot Tickets matching engine + pipeline.

This module has three logical pieces (mirroring the suggest_a_bot stage pattern):
  - MatchingEngine: (Subscription, bib_dict) -> MatchResult
  - Persister: dedup-aware queue insert (added in T13)
  - MatcherRun: pipeline driver (added in T14)
"""

from dataclasses import dataclass
from typing import Any

from hot_tickets.formats import sierra_material_to_format
from hot_tickets.models import Subscription
from hot_tickets.normalize import normalize_author, normalize_subject


@dataclass
class MatchResult:
    matched: bool
    reason: dict[str, Any]


class MatchingEngine:
    """Exact-match scorer. Single-axis subscriptions: author OR subject,
    plus required format and optional branch filters."""

    def match(self, sub: Subscription, bib: dict[str, Any]) -> MatchResult:
        reason: dict[str, Any] = {
            "axis": sub.axis,
            "axis_value": sub.axis_value,
            "format_code": sub.format_code,
            "branch_code": sub.branch_code,
        }

        # Format gate — required
        bib_material = (bib.get("materialType") or {}).get("code", "")
        bib_format = sierra_material_to_format(bib_material)
        if bib_format != sub.format_code:
            return MatchResult(matched=False, reason={**reason, "fail": "format"})

        # Branch gate — only enforced if sub specifies one
        if sub.branch_code is not None:
            bib_branches = {loc["code"] for loc in bib.get("locations", [])}
            if sub.branch_code not in bib_branches:
                return MatchResult(matched=False, reason={**reason, "fail": "branch"})

        # Axis match
        if sub.axis == "author":
            bib_author = bib.get("author", "")
            if not bib_author:
                return MatchResult(matched=False, reason={**reason, "fail": "no_author"})
            bib_key = normalize_author(bib_author)
            if bib_key == sub.axis_value:
                return MatchResult(matched=True,
                                   reason={**reason, "matched_field": "bib.author"})
            return MatchResult(matched=False, reason={**reason, "fail": "author_mismatch"})

        if sub.axis == "subject":
            for subj in bib.get("subjects", []):
                if normalize_subject(subj) == sub.axis_value:
                    return MatchResult(
                        matched=True,
                        reason={**reason, "matched_field": f"bib.subjects[{subj}]"},
                    )
            return MatchResult(matched=False, reason={**reason, "fail": "subject_mismatch"})

        return MatchResult(matched=False, reason={**reason, "fail": "unknown_axis"})
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_matcher_engine.py -v
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/matcher.py tests/unit/test_hot_tickets_matcher_engine.py
git commit -m "feat(hot-tickets): MatchingEngine — exact match on axis + format + branch"
```

---

## Task 13: Persister

**Files:**
- Modify: `src/hot_tickets/matcher.py` (append)
- Test: `tests/unit/test_hot_tickets_dedup.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/unit/test_hot_tickets_dedup.py`:

```python
"""Persister behavior — dedup + attribution across multiple matching subs."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from hot_tickets.matcher import MatchResult, Persister
from hot_tickets.models import create_subscription, get_match


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    db_path = tmp_path / "hot.db"
    subprocess.run([sys.executable, "scripts/init_db.py", "--db", str(db_path)],
                   check=True)
    return db_path


def _bib() -> dict:
    return {
        "id": "b-it",
        "title": "It",
        "author": "King, Stephen",
        "createdDate": "2026-05-11T00:00:00Z",
        "locations": [{"code": "main"}],
        "materialType": {"code": "a"},
    }


def test_persister_queues_first_match(db: Path):
    sub_id = create_subscription(
        db, 100001, "author", "Stephen King", "KING, STEPHEN", "book", None, None
    )
    p = Persister(db, expiration_days=14)
    result = p.queue(
        patron_record_id=100001,
        bib=_bib(),
        primary_sub_id=sub_id,
        primary_reason={"axis": "author"},
        also_matched_sub_ids=[],
    )
    assert result.created is True
    m = get_match(db, result.match_id)
    assert m.subscription_id == sub_id  # type: ignore[union-attr]
    assert m.status == "pending"  # type: ignore[union-attr]


def test_persister_dedups_same_bib_in_same_run(db: Path):
    sub_id = create_subscription(
        db, 100001, "author", "Stephen King", "KING, STEPHEN", "book", None, None
    )
    p = Persister(db, expiration_days=14)
    r1 = p.queue(100001, _bib(), sub_id, {}, [])
    r2 = p.queue(100001, _bib(), sub_id, {}, [])
    assert r1.created is True
    assert r2.created is False
    assert r1.match_id == r2.match_id


def test_persister_records_also_matched_in_reason(db: Path):
    sub_a = create_subscription(
        db, 100001, "author", "Stephen King", "KING, STEPHEN", "book", None, None
    )
    sub_b = create_subscription(
        db, 100001, "subject", "Horror", "HORROR", "book", None, None
    )
    p = Persister(db, expiration_days=14)
    result = p.queue(
        100001, _bib(),
        primary_sub_id=sub_a,
        primary_reason={"axis": "author"},
        also_matched_sub_ids=[sub_b],
    )
    m = get_match(db, result.match_id)
    reason = json.loads(m.match_reason_json)  # type: ignore[union-attr,arg-type]
    assert reason["also_matched_sub_ids"] == [sub_b]
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_dedup.py -v
```

- [ ] **Step 3: Implement Persister**

Append to `src/hot_tickets/matcher.py`:

```python
from pathlib import Path as _Path

from hot_tickets.models import InsertMatchResult, insert_match_if_new, record_event


class Persister:
    """Owns the (patron, bib) dedup contract — inserts new matches via the
    partial-unique-index-aware insert helper and tags audit events."""

    def __init__(self, db_path: _Path, expiration_days: int = 14):
        self.db_path = db_path
        self.expiration_days = expiration_days

    def queue(
        self,
        patron_record_id: int,
        bib: dict[str, Any],
        primary_sub_id: str,
        primary_reason: dict[str, Any],
        also_matched_sub_ids: list[str],
    ) -> InsertMatchResult:
        reason = {
            **primary_reason,
            "also_matched_sub_ids": also_matched_sub_ids,
        }
        bib_branch = None
        locations = bib.get("locations") or []
        if len(locations) == 1:
            bib_branch = locations[0].get("code")
        result = insert_match_if_new(
            db_path=self.db_path,
            subscription_id=primary_sub_id,
            patron_record_id=patron_record_id,
            bib_record_id=bib["id"],
            bib_title=bib.get("title"),
            bib_author=bib.get("author"),
            bib_format=(bib.get("materialType") or {}).get("code"),
            bib_branch=bib_branch,
            match_reason=reason,
            expiration_days=self.expiration_days,
        )
        if result.created:
            record_event(
                self.db_path,
                actor_id="system:matcher",
                event_type="match_created",
                match_id=result.match_id,
                subscription_id=primary_sub_id,
                payload={"bib_id": bib["id"], "reason": reason},
            )
        return result
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_dedup.py -v
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/matcher.py tests/unit/test_hot_tickets_dedup.py
git commit -m "feat(hot-tickets): Persister with dedup + audit event"
```

---

## Task 14: MatcherRun pipeline + watermark

**Files:**
- Modify: `src/hot_tickets/matcher.py` (append)
- Test: `tests/integration/test_hot_tickets_matcher_end_to_end.py`
- Test: `tests/unit/test_hot_tickets_watermark.py`

- [ ] **Step 1: Write the watermark unit tests**

Create `tests/unit/test_hot_tickets_watermark.py`:

```python
"""Watermark behavior in isolation: pulls from completed runs only,
falls back to bootstrap when empty."""

import subprocess
import sys
from pathlib import Path

import pytest

from hot_tickets.matcher import resolve_initial_watermark
from hot_tickets.models import complete_run, error_run, open_run


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    db_path = tmp_path / "hot.db"
    subprocess.run([sys.executable, "scripts/init_db.py", "--db", str(db_path)],
                   check=True)
    return db_path


def test_empty_db_falls_back_to_bootstrap(db: Path):
    assert resolve_initial_watermark(db, bootstrap_since="2026-01-01T00:00:00Z") \
        == "2026-01-01T00:00:00Z"


def test_completed_run_provides_watermark(db: Path):
    r = open_run(db)
    complete_run(db, r, 5, 1, 0, sierra_high_watermark="2026-04-30T00:00:00Z")
    assert resolve_initial_watermark(db, bootstrap_since="2026-01-01T00:00:00Z") \
        == "2026-04-30T00:00:00Z"


def test_errored_run_does_not_block_bootstrap(db: Path):
    r = open_run(db)
    error_run(db, r, partial_watermark="2026-04-15T00:00:00Z")
    assert resolve_initial_watermark(db, bootstrap_since="2026-01-01T00:00:00Z") \
        == "2026-01-01T00:00:00Z"
```

- [ ] **Step 2: Write the integration test**

Create `tests/integration/test_hot_tickets_matcher_end_to_end.py`:

```python
"""End-to-end: fake-Sierra emits bibs → matcher creates matches → watermark advances."""

import subprocess
import sys
from pathlib import Path

import pytest

from hot_tickets.matcher import MatcherRun
from hot_tickets.models import (
    create_subscription,
    get_run,
    last_watermark,
    list_pending_matches,
)
from hot_tickets.sierra_ext import FakeSierraNewAcquisitionsSource


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    db_path = tmp_path / "hot.db"
    subprocess.run([sys.executable, "scripts/init_db.py", "--db", str(db_path)],
                   check=True)
    return db_path


async def test_first_run_finds_seeded_match(db: Path, fake_sierra_base: str):
    sub_id = create_subscription(
        db, 100001, "author", "Stephen King", "KING, STEPHEN", "book", None, None
    )
    source = FakeSierraNewAcquisitionsSource(fake_sierra_base, "fake_key", "fake_secret")
    run = MatcherRun(db_path=db, source=source, bootstrap_since="2026-01-01T00:00:00Z",
                     per_sub_cap=10)
    run_id = await run.execute()

    r = get_run(db, run_id)
    assert r.status == "completed"  # type: ignore[union-attr]
    assert r.matches_created >= 1  # type: ignore[union-attr]

    pending = list_pending_matches(db, 100001)
    assert len(pending) >= 1


async def test_second_run_is_no_op(db: Path, fake_sierra_base: str):
    create_subscription(db, 100001, "author", "Stephen King", "KING, STEPHEN",
                       "book", None, None)
    source = FakeSierraNewAcquisitionsSource(fake_sierra_base, "fake_key", "fake_secret")
    run = MatcherRun(db, source, "2026-01-01T00:00:00Z", per_sub_cap=10)
    await run.execute()
    matches_after_first = len(list_pending_matches(db, 100001))

    run2 = MatcherRun(db, source, "2026-01-01T00:00:00Z", per_sub_cap=10)
    await run2.execute()
    matches_after_second = len(list_pending_matches(db, 100001))

    assert matches_after_second == matches_after_first  # dedup held
    # And watermark advanced
    assert last_watermark(db) is not None


async def test_run_with_no_active_subs_is_no_op(db: Path, fake_sierra_base: str):
    source = FakeSierraNewAcquisitionsSource(fake_sierra_base, "fake_key", "fake_secret")
    run = MatcherRun(db, source, "2026-01-01T00:00:00Z", per_sub_cap=10)
    run_id = await run.execute()
    r = get_run(db, run_id)
    assert r.status == "completed"  # type: ignore[union-attr]
    assert r.matches_created == 0  # type: ignore[union-attr]
```

- [ ] **Step 3: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_watermark.py \
                  tests/integration/test_hot_tickets_matcher_end_to_end.py -v
```

- [ ] **Step 4: Implement MatcherRun + resolve_initial_watermark**

Append to `src/hot_tickets/matcher.py`:

```python
from hot_tickets.models import (
    complete_run,
    error_run,
    last_watermark,
    list_active_subscriptions,
    open_run,
    update_run_watermark,
)


def resolve_initial_watermark(db_path: _Path, bootstrap_since: str) -> str:
    return last_watermark(db_path) or bootstrap_since


class MatcherRun:
    """Drives one matcher tick:
       1) Ask the source for bibs since watermark
       2) For each bib, match against every active sub
       3) Persister.queue the survivor (respects per-sub cap + dedup)
       4) Advance watermark per bib
       5) Close run as completed (or error)
    """

    def __init__(
        self,
        db_path: _Path,
        source,                       # NewAcquisitionsSource
        bootstrap_since: str,
        per_sub_cap: int = 10,
        expiration_days: int = 14,
    ):
        self.db_path = db_path
        self.source = source
        self.bootstrap_since = bootstrap_since
        self.per_sub_cap = per_sub_cap
        self.engine = MatchingEngine()
        self.persister = Persister(db_path, expiration_days=expiration_days)

    async def execute(self) -> str:
        run_id = open_run(self.db_path)
        since = resolve_initial_watermark(self.db_path, self.bootstrap_since)
        new_items = 0
        matches_created = 0
        errors = 0
        last_seen_ts: str | None = None
        per_sub_counter: dict[str, int] = {}

        try:
            subs = list_active_subscriptions(self.db_path)
            if not subs:
                complete_run(self.db_path, run_id, 0, 0, 0, sierra_high_watermark=since)
                return run_id

            async for bib in self.source.fetch_since(since):
                new_items += 1
                # Find ALL matching subs (across all patrons) for this bib.
                bib_matches_by_patron: dict[int, list[tuple[str, dict]]] = {}
                for sub in subs:
                    result = self.engine.match(sub, bib)
                    if result.matched:
                        bib_matches_by_patron.setdefault(sub.patron_record_id, []).append(
                            (sub.subscription_id, result.reason),
                        )

                for patron_id, hits in bib_matches_by_patron.items():
                    primary_sub_id, primary_reason = hits[0]
                    others = [sid for sid, _ in hits[1:]]
                    # Per-sub cap (across this single run)
                    if per_sub_counter.get(primary_sub_id, 0) >= self.per_sub_cap:
                        continue
                    insert = self.persister.queue(
                        patron_record_id=patron_id,
                        bib=bib,
                        primary_sub_id=primary_sub_id,
                        primary_reason=primary_reason,
                        also_matched_sub_ids=others,
                    )
                    if insert.created:
                        matches_created += 1
                        per_sub_counter[primary_sub_id] = (
                            per_sub_counter.get(primary_sub_id, 0) + 1
                        )

                last_seen_ts = bib.get("createdDate") or last_seen_ts
                if last_seen_ts:
                    update_run_watermark(self.db_path, run_id, last_seen_ts)

            complete_run(
                self.db_path, run_id, new_items, matches_created, errors,
                sierra_high_watermark=last_seen_ts or since,
            )
        except Exception:
            error_run(self.db_path, run_id, partial_watermark=last_seen_ts)
            raise
        return run_id
```

- [ ] **Step 5: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_watermark.py \
                  tests/integration/test_hot_tickets_matcher_end_to_end.py -v
```

- [ ] **Step 6: Commit**

```bash
git add src/hot_tickets/matcher.py tests/unit/test_hot_tickets_watermark.py \
        tests/integration/test_hot_tickets_matcher_end_to_end.py
git commit -m "feat(hot-tickets): MatcherRun pipeline with watermark + per-sub cap"
```

---

## Task 15: Expiration sweep entry point

**Files:**
- Modify: `src/hot_tickets/matcher.py` (append)
- Test: extend `tests/unit/test_hot_tickets_models.py` with a sweep+event test

- [ ] **Step 1: Write the failing test**

Append to `tests/unit/test_hot_tickets_models.py`:

```python
def test_expire_then_run_sweeper_emits_events(db: Path):
    from hot_tickets.matcher import run_expiration_sweep
    from hot_tickets.models import (
        create_subscription,
        get_match,
        insert_match_if_new,
        list_events,
    )

    sub_id = create_subscription(db, 100001, "author", "x", "X", "book", None, None)
    r = insert_match_if_new(db, sub_id, 100001, "b1", "T", "A", "book", None, {}, 14)
    with sqlite3.connect(db) as conn:
        conn.execute(
            "UPDATE hot_ticket_matches SET expires_ts = '2020-01-01T00:00:00Z' "
            "WHERE match_id = ?",
            (r.match_id,),
        )
        conn.commit()

    count = run_expiration_sweep(db)
    assert count == 1
    assert get_match(db, r.match_id).status == "expired"  # type: ignore[union-attr]
    events = list_events(db)
    assert any(e["event_type"] == "match_expired" and e["match_id"] == r.match_id
               for e in events)
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v -k expir
```

- [ ] **Step 3: Implement the sweep entry point**

Append to `src/hot_tickets/matcher.py`:

```python
from hot_tickets.models import expire_pending_matches


def run_expiration_sweep(db_path: _Path) -> int:
    """Expire all pending matches past their expires_ts and emit per-row events.

    Called from the `--expire` CLI path (Task 16). Decoupled from the matcher
    timer so it keeps running even when Sierra is unreachable.
    """
    # Snapshot which rows are about to expire so we can emit events per-row.
    import sqlite3 as _sqlite

    with _sqlite.connect(str(db_path)) as conn:
        conn.row_factory = _sqlite.Row
        about_to_expire = [
            r["match_id"]
            for r in conn.execute(
                "SELECT match_id FROM hot_ticket_matches "
                "WHERE status = 'pending' AND expires_ts < datetime('now')"
            ).fetchall()
        ]
    count = expire_pending_matches(db_path)
    for mid in about_to_expire:
        record_event(
            db_path,
            actor_id="system:expire-sweep",
            event_type="match_expired",
            match_id=mid,
        )
    return count
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_models.py -v -k expir
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/matcher.py tests/unit/test_hot_tickets_models.py
git commit -m "feat(hot-tickets): expiration sweep entry point + per-row events"
```

---

## Task 16: CLI `run.py` with `--match` and `--expire`

**Files:**
- Modify: `src/hot_tickets/run.py` (replace stub)
- Test: `tests/unit/test_hot_tickets_cli.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/unit/test_hot_tickets_cli.py`:

```python
"""CLI flag dispatch for hot_tickets.run."""

import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    db_path = tmp_path / "hot.db"
    subprocess.run([sys.executable, "scripts/init_db.py", "--db", str(db_path)],
                   check=True)
    return db_path


def _yaml(db: Path, fake_sierra_url: str) -> Path:
    cfg = db.parent / "datasette.yaml"
    cfg.write_text(
        "plugins:\n"
        "  datasette-suggest-purchase:\n"
        f"    suggest_db_path: {db}\n"
        f"    sierra_api_base: {fake_sierra_url}\n"
        "    sierra_client_key: fake_key\n"
        "    sierra_client_secret: fake_secret\n"
        "  hot-tickets:\n"
        "    per_sub_match_cap: 10\n"
        "    bootstrap_since: 2026-01-01T00:00:00Z\n"
        "    expiration_days: 14\n"
        "    branches:\n"
        "      - {code: main, display_name: Main}\n"
    )
    return cfg


def test_no_args_exits_with_error(db: Path):
    result = subprocess.run(
        [sys.executable, "-m", "hot_tickets", "--db", str(db)],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "match" in result.stderr.lower() or "expire" in result.stderr.lower()


def test_match_runs_pipeline(db: Path, fake_sierra_base: str):
    yaml_path = _yaml(db, fake_sierra_base)
    result = subprocess.run(
        [sys.executable, "-m", "hot_tickets", "--match",
         "--config", str(yaml_path), "--db", str(db), "--once"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr


def test_expire_runs_sweep(db: Path):
    yaml_path = _yaml(db, "http://unused")
    result = subprocess.run(
        [sys.executable, "-m", "hot_tickets", "--expire",
         "--config", str(yaml_path), "--db", str(db)],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr


def test_unknown_flag_errors(db: Path):
    result = subprocess.run(
        [sys.executable, "-m", "hot_tickets", "--blorp"],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_cli.py -v
```

- [ ] **Step 3: Implement run.py**

Replace `src/hot_tickets/run.py` (previously a stub):

```python
"""CLI entry point for hot_tickets.

Two dispatch modes, each driven by its own systemd quadlet timer:
  --match : run the matcher pipeline (poll Sierra new acquisitions → queue matches)
  --expire: run the expiration sweep (pure DB hygiene; no Sierra calls)

Exactly one of --match / --expire must be supplied.
"""

import argparse
import asyncio
import sys
from pathlib import Path

import yaml


def _load_config(config_path: Path) -> dict:
    with open(config_path) as f:
        full = yaml.safe_load(f) or {}
    plugins = (full.get("plugins") or {})
    return {
        "sierra": plugins.get("datasette-suggest-purchase") or {},
        "hot_tickets": plugins.get("hot-tickets") or {},
    }


def _run_match(args, cfg: dict) -> int:
    from hot_tickets.matcher import MatcherRun
    from hot_tickets.sierra_ext import FakeSierraNewAcquisitionsSource

    sierra_base = cfg["sierra"].get("sierra_api_base", "http://127.0.0.1:9009/iii/sierra-api")
    source = FakeSierraNewAcquisitionsSource(
        base_url=sierra_base,
        client_key=cfg["sierra"].get("sierra_client_key", "fake_key"),
        client_secret=cfg["sierra"].get("sierra_client_secret", "fake_secret"),
    )
    ht_cfg = cfg["hot_tickets"]
    run = MatcherRun(
        db_path=Path(args.db),
        source=source,
        bootstrap_since=ht_cfg.get("bootstrap_since", "2026-01-01T00:00:00Z"),
        per_sub_cap=ht_cfg.get("per_sub_match_cap", 10),
        expiration_days=ht_cfg.get("expiration_days", 14),
    )
    asyncio.run(run.execute())
    return 0


def _run_expire(args, cfg: dict) -> int:
    from hot_tickets.matcher import run_expiration_sweep

    count = run_expiration_sweep(Path(args.db))
    print(f"expired {count} matches")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="hot_tickets")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--match", action="store_true",
                      help="Run the matcher pipeline.")
    mode.add_argument("--expire", action="store_true",
                      help="Run the expiration sweep.")
    p.add_argument("--config", type=Path, required=False,
                   default=Path("datasette.yaml"))
    p.add_argument("--db", required=True,
                   help="Path to suggest_purchase.db")
    p.add_argument("--once", action="store_true",
                   help="One-shot mode (current default; flag kept for parity "
                        "with the suggest-a-bot CLI).")
    args = p.parse_args()

    cfg = _load_config(args.config)
    if args.match:
        return _run_match(args, cfg)
    return _run_expire(args, cfg)


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/unit/test_hot_tickets_cli.py -v
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/run.py tests/unit/test_hot_tickets_cli.py
git commit -m "feat(hot-tickets): CLI with --match / --expire dispatch"
```

---

## Task 17: Plugin entrypoint + register_routes scaffolding

**Files:**
- Create: `src/hot_tickets/plugin.py`
- Modify: `src/hot_tickets/__init__.py` (re-export hooks)
- Test: `tests/integration/test_hot_tickets_permissions.py` (anonymous redirect check; routes-exist check)

- [ ] **Step 1: Write the failing tests**

Create `tests/integration/test_hot_tickets_permissions.py`:

```python
"""Permission and CSRF coverage for /hot-tickets/* routes.

Anonymous patrons must be redirected to login; signed-in patrons can only
see their own data; staff can view all data via Datasette table views.
"""

import pytest


async def test_anonymous_landing_redirects_to_login(datasette):
    resp = await datasette.client.get("/hot-tickets")
    assert resp.status_code in (302, 303)
    assert "/suggest-purchase" in resp.headers["location"]  # patron login


async def test_anonymous_queue_redirects(datasette):
    resp = await datasette.client.get("/hot-tickets/queue")
    assert resp.status_code in (302, 303)


async def test_anonymous_new_form_redirects(datasette):
    resp = await datasette.client.get("/hot-tickets/subscriptions/new")
    assert resp.status_code in (302, 303)
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_permissions.py -v
```

- [ ] **Step 3: Implement plugin entrypoint + auth gate**

Create `src/hot_tickets/plugin.py`:

```python
"""Datasette hooks for Hot Tickets.

This module exposes register_routes() to mount /hot-tickets/* endpoints.
The patron-auth path mirrors what datasette_suggest_purchase does — read
the ds_actor cookie and require principal_type=patron. Routes that touch
patron data must check actor.principal_id matches the path's patron context.
"""

from typing import Any

from datasette import Response, hookimpl


def _get_actor(request) -> dict[str, Any] | None:
    """Lift the patron actor out of the ds_actor cookie. Returns None for
    anonymous or non-patron actors. Mirrors datasette_suggest_purchase's
    actor extraction."""
    actor = request.actor
    if not actor:
        return None
    if actor.get("principal_type") != "patron":
        return None
    return actor


def _redirect_to_patron_login(request) -> Response:
    return_to = request.path + ("?" + request.query_string if request.query_string else "")
    return Response.redirect(f"/suggest-purchase?returnTo={return_to}")


async def landing(request, datasette):
    actor = _get_actor(request)
    if actor is None:
        return _redirect_to_patron_login(request)
    # Real implementation in Task 19; this stub makes routes-exist tests pass.
    return Response.html("<p>Hot Tickets landing — to be implemented in Task 19.</p>")


async def sub_new_form(request, datasette):
    if _get_actor(request) is None:
        return _redirect_to_patron_login(request)
    return Response.html("<p>Sub form stub.</p>")


async def queue(request, datasette):
    if _get_actor(request) is None:
        return _redirect_to_patron_login(request)
    return Response.html("<p>Queue stub.</p>")


@hookimpl
def register_routes():
    return [
        (r"^/hot-tickets$", landing),
        (r"^/hot-tickets/subscriptions/new$", sub_new_form),
        (r"^/hot-tickets/queue$", queue),
    ]
```

Now wire it through `__init__.py` — mirroring `src/datasette_suggest_purchase/__init__.py`'s pattern of importing every hookimpl from `plugin.py` and listing them in `__all__`. Datasette/pluggy discovers hooks as module-level attributes of the entry-point target, so every `@hookimpl` defined in `plugin.py` MUST be re-exported here.

Replace `src/hot_tickets/__init__.py`:

```python
"""Hot Tickets Datasette plugin — entry point.

Re-exports every hookimpl from plugin.py so Datasette's plugin loader (which
binds to module-level attributes) can find them.
"""

from hot_tickets.plugin import register_routes

__version__ = "0.1.0"

__all__ = ["register_routes"]
```

**Reminder for later tasks:** every time a new `@hookimpl`-decorated function is added in `plugin.py` (Task 18 adds `prepare_jinja2_environment`, for example), the import line and `__all__` here MUST be extended in the same task. A hook that isn't re-exported is silently inactive.

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_permissions.py -v
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/__init__.py src/hot_tickets/plugin.py \
        tests/integration/test_hot_tickets_permissions.py
git commit -m "feat(hot-tickets): plugin entrypoint + route scaffolding + auth gate"
```

---

## Task 18: Subscription create route + form

**Files:**
- Modify: `src/hot_tickets/plugin.py` (replace `sub_new_form` stub; add POST handler)
- Create: `src/hot_tickets/templates/sub_form.html`
- Test: `tests/integration/test_hot_tickets_subscription_flow.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/integration/test_hot_tickets_subscription_flow.py`:

```python
"""Patron subscription CRUD flow."""

import pytest


async def _login_patron(datasette, barcode="12345678901234", pin="1234"):
    """Log in via the existing patron login route; returns the session cookie."""
    resp = await datasette.client.post(
        "/suggest-purchase/login",
        data={"barcode": barcode, "pin": pin},
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303)
    return resp.cookies


async def test_create_sub_form_renders(datasette):
    cookies = await _login_patron(datasette)
    resp = await datasette.client.get("/hot-tickets/subscriptions/new", cookies=cookies)
    assert resp.status_code == 200
    assert "Track" in resp.text or "axis" in resp.text.lower()
    assert "Format" in resp.text or "format" in resp.text.lower()


async def test_create_sub_post_persists(datasette):
    from hot_tickets.models import list_subscriptions

    cookies = await _login_patron(datasette)
    # Get CSRF token from the form page first.
    form_resp = await datasette.client.get("/hot-tickets/subscriptions/new", cookies=cookies)
    csrf = _extract_csrf(form_resp.text)

    resp = await datasette.client.post(
        "/hot-tickets/subscriptions",
        data={
            "csrftoken": csrf,
            "axis": "author",
            "axis_value": "Stephen King",
            "format_code": "book",
            "branch_code": "",  # empty = any branch
            "label": "King books",
        },
        cookies=cookies,
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303)

    # DB visible via the datasette plugin config path.
    db_path = _db_path_from(datasette)
    subs = list_subscriptions(db_path, patron_record_id=100001)
    assert len(subs) == 1
    assert subs[0].axis == "author"
    assert subs[0].axis_value_raw == "Stephen King"
    assert subs[0].axis_value == "KING, STEPHEN"


def _extract_csrf(html: str) -> str:
    import re

    m = re.search(r'name="csrftoken"\s+value="([^"]+)"', html)
    assert m, "csrftoken not found in form HTML"
    return m.group(1)


def _db_path_from(datasette) -> "Path":
    from pathlib import Path

    return Path(datasette.plugin_config("datasette-suggest-purchase")["suggest_db_path"])


async def test_create_sub_without_csrf_rejected(datasette):
    cookies = await _login_patron(datasette)
    resp = await datasette.client.post(
        "/hot-tickets/subscriptions",
        data={"axis": "author", "axis_value": "Stephen King", "format_code": "book"},
        cookies=cookies,
        follow_redirects=False,
    )
    assert resp.status_code == 403
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_subscription_flow.py -v
```

- [ ] **Step 3: Implement form + POST handler**

Create `src/hot_tickets/templates/sub_form.html`:

```html
{% extends "base.html" %}
{% block content %}
<h1>New Hot Tickets subscription</h1>
<form method="post" action="/hot-tickets/subscriptions">
  <input type="hidden" name="csrftoken" value="{{ csrftoken() }}">

  <fieldset>
    <legend>Track</legend>
    <label><input type="radio" name="axis" value="author" required> Author</label>
    <label><input type="radio" name="axis" value="subject"> Subject</label>
  </fieldset>

  <p>
    <label>Value
      <input type="text" name="axis_value" required
             placeholder="e.g., King, Stephen — Sierra's last-name-first convention">
    </label>
  </p>

  <p>
    <label>Format
      <select name="format_code" required>
        {% for code, label in format_choices %}
          <option value="{{ code }}">{{ label }}</option>
        {% endfor %}
      </select>
    </label>
  </p>

  <p>
    <label>Branch
      <select name="branch_code">
        <option value="">Any branch</option>
        {% for b in branches %}
          <option value="{{ b.code }}">{{ b.display_name }}</option>
        {% endfor %}
      </select>
    </label>
  </p>

  <p>
    <label>Nickname (optional)
      <input type="text" name="label" placeholder="My label for this subscription">
    </label>
  </p>

  <button type="submit">Create subscription</button>
</form>
{% endblock %}
```

Replace handlers in `src/hot_tickets/plugin.py`:

```python
from hot_tickets.formats import FORMAT_CHOICES, is_valid_format
from hot_tickets.models import create_subscription, record_event
from hot_tickets.normalize import normalize_author, normalize_subject
from pathlib import Path as _Path


def _db_path(datasette) -> _Path:
    cfg = datasette.plugin_config("datasette-suggest-purchase") or {}
    return _Path(cfg.get("suggest_db_path", "suggest_purchase.db"))


def _branches(datasette) -> list[dict]:
    cfg = datasette.plugin_config("hot-tickets") or {}
    return cfg.get("branches", [])


async def sub_new_form(request, datasette):
    actor = _get_actor(request)
    if actor is None:
        return _redirect_to_patron_login(request)
    return Response.html(
        await datasette.render_template(
            "sub_form.html",
            {"format_choices": FORMAT_CHOICES, "branches": _branches(datasette)},
            request=request,
        )
    )


async def sub_create(request, datasette):
    actor = _get_actor(request)
    if actor is None:
        return _redirect_to_patron_login(request)
    form = await request.post_vars()

    axis = form.get("axis", "")
    if axis not in ("author", "subject"):
        return Response.text("invalid axis", status=400)

    raw = (form.get("axis_value") or "").strip()
    if not raw:
        return Response.text("axis_value required", status=400)

    format_code = form.get("format_code", "")
    if not is_valid_format(format_code):
        return Response.text("invalid format_code", status=400)

    branch_code = (form.get("branch_code") or "").strip() or None
    label = (form.get("label") or "").strip() or None

    normalized = (
        normalize_author(raw) if axis == "author" else normalize_subject(raw)
    )

    sub_id = create_subscription(
        db_path=_db_path(datasette),
        patron_record_id=int(actor["principal_id"]),
        axis=axis,
        axis_value_raw=raw,
        axis_value=normalized,
        format_code=format_code,
        branch_code=branch_code,
        label=label,
    )
    record_event(
        _db_path(datasette),
        actor_id=f"patron:{actor['principal_id']}",
        event_type="sub_created",
        subscription_id=sub_id,
        payload={"axis": axis, "axis_value": normalized},
    )
    return Response.redirect("/hot-tickets?created=" + sub_id)


@hookimpl
def register_routes():
    return [
        (r"^/hot-tickets$", landing),
        (r"^/hot-tickets/subscriptions/new$", sub_new_form),
        (r"^/hot-tickets/subscriptions$", sub_create),
        (r"^/hot-tickets/queue$", queue),
    ]
```

Datasette's template loader needs to know about the package's `templates/` dir. Mirror datasette_suggest_purchase's approach — add a `prepare_jinja2_environment` hook in plugin.py:

```python
@hookimpl
def prepare_jinja2_environment(env):
    from jinja2 import ChoiceLoader, PackageLoader

    env.loader = ChoiceLoader([
        env.loader,
        PackageLoader("hot_tickets", "templates"),
    ])
```

And update `src/hot_tickets/__init__.py` to re-export it (Datasette only sees hookimpls that are module-level attributes of the entry-point target):

```python
"""Hot Tickets Datasette plugin — entry point."""

from hot_tickets.plugin import prepare_jinja2_environment, register_routes

__version__ = "0.1.0"

__all__ = ["prepare_jinja2_environment", "register_routes"]
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_subscription_flow.py -v
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/plugin.py src/hot_tickets/templates/sub_form.html \
        tests/integration/test_hot_tickets_subscription_flow.py
git commit -m "feat(hot-tickets): subscription create form + POST handler"
```

---

## Task 19: Subscription list + pause/resume/delete + landing page

**Files:**
- Modify: `src/hot_tickets/plugin.py`
- Create: `src/hot_tickets/templates/landing.html`
- Create: `src/hot_tickets/templates/my_subs.html`
- Modify: `tests/integration/test_hot_tickets_subscription_flow.py` (extend)

- [ ] **Step 1: Add tests**

Append to `tests/integration/test_hot_tickets_subscription_flow.py`:

```python
async def test_landing_shows_active_subs(datasette):
    cookies = await _login_patron(datasette)
    # Create one sub via the API
    form = await datasette.client.get("/hot-tickets/subscriptions/new", cookies=cookies)
    csrf = _extract_csrf(form.text)
    await datasette.client.post(
        "/hot-tickets/subscriptions",
        data={"csrftoken": csrf, "axis": "author", "axis_value": "Stephen King",
              "format_code": "book", "branch_code": "", "label": "King books"},
        cookies=cookies,
    )
    resp = await datasette.client.get("/hot-tickets", cookies=cookies)
    assert resp.status_code == 200
    assert "King books" in resp.text


async def test_pause_resume_delete(datasette):
    from hot_tickets.models import get_subscription

    cookies = await _login_patron(datasette)
    form = await datasette.client.get("/hot-tickets/subscriptions/new", cookies=cookies)
    csrf = _extract_csrf(form.text)
    create_resp = await datasette.client.post(
        "/hot-tickets/subscriptions",
        data={"csrftoken": csrf, "axis": "author", "axis_value": "Stephen King",
              "format_code": "book"},
        cookies=cookies,
        follow_redirects=False,
    )
    sub_id = create_resp.headers["location"].split("=")[-1]

    db_path = _db_path_from(datasette)

    landing = await datasette.client.get("/hot-tickets", cookies=cookies)
    csrf2 = _extract_csrf(landing.text)
    await datasette.client.post(
        f"/hot-tickets/subscriptions/{sub_id}/pause",
        data={"csrftoken": csrf2}, cookies=cookies,
    )
    assert get_subscription(db_path, sub_id).status == "paused"  # type: ignore[union-attr]

    await datasette.client.post(
        f"/hot-tickets/subscriptions/{sub_id}/resume",
        data={"csrftoken": csrf2}, cookies=cookies,
    )
    assert get_subscription(db_path, sub_id).status == "active"  # type: ignore[union-attr]

    await datasette.client.post(
        f"/hot-tickets/subscriptions/{sub_id}/delete",
        data={"csrftoken": csrf2}, cookies=cookies,
    )
    assert get_subscription(db_path, sub_id).status == "deleted"  # type: ignore[union-attr]


async def test_patron_a_cannot_pause_patron_b_sub(datasette):
    """Cross-patron permission check — must 404 or 403."""
    from hot_tickets.models import create_subscription

    db_path = _db_path_from(datasette)
    other_sub = create_subscription(
        db_path, patron_record_id=999_999, axis="author",
        axis_value_raw="x", axis_value="X", format_code="book",
        branch_code=None, label=None,
    )

    cookies = await _login_patron(datasette)  # patron 100001
    form = await datasette.client.get("/hot-tickets/subscriptions/new", cookies=cookies)
    csrf = _extract_csrf(form.text)
    resp = await datasette.client.post(
        f"/hot-tickets/subscriptions/{other_sub}/pause",
        data={"csrftoken": csrf}, cookies=cookies,
    )
    assert resp.status_code in (403, 404)
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_subscription_flow.py -v
```

- [ ] **Step 3: Implement landing + my_subs + lifecycle routes**

Create `src/hot_tickets/templates/landing.html`:

```html
{% extends "base.html" %}
{% block content %}
<h1>Hot Tickets</h1>
{% if subs %}
<p><a href="/hot-tickets/queue">View pending matches ({{ pending_count }})</a></p>
<h2>Your subscriptions</h2>
<ul>
  {% for sub in subs %}
  <li>
    <strong>{{ sub.label or sub.axis_value_raw }}</strong> —
    {{ sub.axis }}: {{ sub.axis_value_raw }}, format: {{ sub.format_code }}
    {% if sub.branch_code %}, branch: {{ sub.branch_code }}{% endif %}
    ({{ sub.status }})
    <form method="post" style="display:inline"
          action="/hot-tickets/subscriptions/{{ sub.subscription_id }}/{% if sub.status == 'active' %}pause{% else %}resume{% endif %}">
      <input type="hidden" name="csrftoken" value="{{ csrftoken() }}">
      <button type="submit">{% if sub.status == 'active' %}Pause{% else %}Resume{% endif %}</button>
    </form>
    <form method="post" style="display:inline"
          action="/hot-tickets/subscriptions/{{ sub.subscription_id }}/delete">
      <input type="hidden" name="csrftoken" value="{{ csrftoken() }}">
      <button type="submit">Delete</button>
    </form>
  </li>
  {% endfor %}
</ul>
{% else %}
<p>You don't have any subscriptions yet.</p>
{% endif %}
<p><a href="/hot-tickets/subscriptions/new">Create a new subscription</a></p>
{% endblock %}
```

Replace handlers in `plugin.py`:

```python
from hot_tickets.models import (
    get_subscription,
    list_pending_matches,
    list_subscriptions,
    update_subscription_status,
)


async def landing(request, datasette):
    actor = _get_actor(request)
    if actor is None:
        return _redirect_to_patron_login(request)
    db_path = _db_path(datasette)
    patron_id = int(actor["principal_id"])
    subs = list_subscriptions(db_path, patron_id)
    pending = list_pending_matches(db_path, patron_id)
    return Response.html(
        await datasette.render_template(
            "landing.html",
            {"subs": subs, "pending_count": len(pending)},
            request=request,
        )
    )


def _require_own_sub(db_path, actor, sub_id):
    """Return the sub if owned by `actor`, else None (caller returns 404/403)."""
    sub = get_subscription(db_path, sub_id)
    if sub is None:
        return None
    if sub.patron_record_id != int(actor["principal_id"]):
        return None
    return sub


async def _sub_status_op(request, datasette, target_status: str, event_type: str):
    actor = _get_actor(request)
    if actor is None:
        return _redirect_to_patron_login(request)
    sub_id = request.url_vars["id"]
    db_path = _db_path(datasette)
    sub = _require_own_sub(db_path, actor, sub_id)
    if sub is None:
        return Response.text("not found", status=404)
    update_subscription_status(db_path, sub_id, target_status)
    record_event(
        db_path,
        actor_id=f"patron:{actor['principal_id']}",
        event_type=event_type,
        subscription_id=sub_id,
    )
    return Response.redirect("/hot-tickets")


async def sub_pause(request, datasette):
    return await _sub_status_op(request, datasette, "paused", "sub_paused")


async def sub_resume(request, datasette):
    return await _sub_status_op(request, datasette, "active", "sub_resumed")


async def sub_delete(request, datasette):
    return await _sub_status_op(request, datasette, "deleted", "sub_deleted")


# Update register_routes:
@hookimpl
def register_routes():
    return [
        (r"^/hot-tickets$", landing),
        (r"^/hot-tickets/subscriptions/new$", sub_new_form),
        (r"^/hot-tickets/subscriptions$", sub_create),
        (r"^/hot-tickets/subscriptions/(?P<id>[a-f0-9]+)/pause$", sub_pause),
        (r"^/hot-tickets/subscriptions/(?P<id>[a-f0-9]+)/resume$", sub_resume),
        (r"^/hot-tickets/subscriptions/(?P<id>[a-f0-9]+)/delete$", sub_delete),
        (r"^/hot-tickets/queue$", queue),
    ]
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_subscription_flow.py -v
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/plugin.py src/hot_tickets/templates/landing.html \
        tests/integration/test_hot_tickets_subscription_flow.py
git commit -m "feat(hot-tickets): landing page + pause/resume/delete routes"
```

---

## Task 20: Queue route + template

**Files:**
- Modify: `src/hot_tickets/plugin.py`
- Create: `src/hot_tickets/templates/my_queue.html`
- Create: `src/hot_tickets/templates/match_card.html`
- Test: `tests/integration/test_hot_tickets_queue_flow.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/integration/test_hot_tickets_queue_flow.py`:

```python
"""Patron queue view — pending and recently-expired matches."""

import pytest


async def _seed_match(datasette, patron_id: int = 100001) -> str:
    from hot_tickets.models import create_subscription, insert_match_if_new
    from pathlib import Path

    cfg = datasette.plugin_config("datasette-suggest-purchase")
    db_path = Path(cfg["suggest_db_path"])
    sub_id = create_subscription(
        db_path, patron_id, "author", "Stephen King", "KING, STEPHEN",
        "book", None, "King books"
    )
    r = insert_match_if_new(
        db_path, sub_id, patron_id, "b-it", "It", "King, Stephen", "book", "main",
        {"axis": "author"}, expiration_days=14,
    )
    return r.match_id


async def _login(datasette, barcode="12345678901234", pin="1234"):
    resp = await datasette.client.post(
        "/suggest-purchase/login",
        data={"barcode": barcode, "pin": pin},
        follow_redirects=False,
    )
    return resp.cookies


async def test_queue_lists_pending_matches(datasette):
    match_id = await _seed_match(datasette)
    cookies = await _login(datasette)
    resp = await datasette.client.get("/hot-tickets/queue", cookies=cookies)
    assert resp.status_code == 200
    assert "It" in resp.text
    assert "King" in resp.text


async def test_queue_hides_matches_from_other_patrons(datasette):
    await _seed_match(datasette, patron_id=999_999)  # different patron
    cookies = await _login(datasette)  # patron 100001
    resp = await datasette.client.get("/hot-tickets/queue", cookies=cookies)
    assert resp.status_code == 200
    assert "It" not in resp.text
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_queue_flow.py -v
```

- [ ] **Step 3: Implement queue + templates**

Create `src/hot_tickets/templates/my_queue.html`:

```html
{% extends "base.html" %}
{% block content %}
<h1>Hot Tickets — Your queue</h1>
{% if pending %}
<section>
  {% for m in pending %}
    {% include "match_card.html" %}
  {% endfor %}
</section>
{% else %}
<p>Nothing pending right now. Matches show up here after the matcher runs.</p>
{% endif %}

{% if expired %}
<details>
  <summary>Recently expired ({{ expired|length }})</summary>
  <ul>
    {% for m in expired %}
      <li>{{ m.bib_title }} — {{ m.bib_author }} (expired {{ m.expires_ts }})</li>
    {% endfor %}
  </ul>
</details>
{% endif %}
{% endblock %}
```

Create `src/hot_tickets/templates/match_card.html`:

```html
<article class="match-card" id="match-{{ m.match_id }}">
  <h3>{{ m.bib_title or "(untitled)" }}</h3>
  <p>{{ m.bib_author or "" }} · {{ m.bib_format or "" }}
     {% if m.bib_branch %} · Lands at {{ m.bib_branch }}{% endif %}</p>
  <p><small>Matched {{ m.matched_ts }}</small></p>
  <form method="post" action="/hot-tickets/matches/{{ m.match_id }}/confirm"
        style="display:inline">
    <input type="hidden" name="csrftoken" value="{{ csrftoken() }}">
    <button type="submit">Confirm hold</button>
  </form>
  <form method="post" action="/hot-tickets/matches/{{ m.match_id }}/dismiss"
        style="display:inline">
    <input type="hidden" name="csrftoken" value="{{ csrftoken() }}">
    <button type="submit">Dismiss</button>
  </form>
</article>
```

Replace `queue` handler in plugin.py:

```python
from hot_tickets.models import list_pending_matches, list_recently_expired


async def queue(request, datasette):
    actor = _get_actor(request)
    if actor is None:
        return _redirect_to_patron_login(request)
    patron_id = int(actor["principal_id"])
    db_path = _db_path(datasette)
    pending = list_pending_matches(db_path, patron_id)
    expired = list_recently_expired(db_path, patron_id, days=7)
    return Response.html(
        await datasette.render_template(
            "my_queue.html",
            {"pending": pending, "expired": expired},
            request=request,
        )
    )
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_queue_flow.py -v
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/plugin.py src/hot_tickets/templates/my_queue.html \
        src/hot_tickets/templates/match_card.html \
        tests/integration/test_hot_tickets_queue_flow.py
git commit -m "feat(hot-tickets): queue page with pending + recently-expired sections"
```

---

## Task 21: Confirm route (Sierra place_hold + typed error dispatch)

**Files:**
- Modify: `src/hot_tickets/plugin.py`
- Test: `tests/integration/test_hot_tickets_errors.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/integration/test_hot_tickets_errors.py`:

```python
"""Confirm-time error dispatch — Sierra-side hold failures."""

from pathlib import Path

import pytest


async def _seed_match(datasette, bib_id: str, patron_id: int = 100001) -> str:
    from hot_tickets.models import create_subscription, insert_match_if_new

    db_path = Path(datasette.plugin_config("datasette-suggest-purchase")["suggest_db_path"])
    sub_id = create_subscription(
        db_path, patron_id, "author", "x", "X", "book", None, None
    )
    return insert_match_if_new(
        db_path, sub_id, patron_id, bib_id, "T", "A", "book", "main", {}, 14,
    ).match_id


async def _login(datasette):
    resp = await datasette.client.post(
        "/suggest-purchase/login",
        data={"barcode": "12345678901234", "pin": "1234"},
        follow_redirects=False,
    )
    return resp.cookies


async def _csrf(datasette, cookies):
    landing = await datasette.client.get("/hot-tickets/queue", cookies=cookies)
    import re
    m = re.search(r'name="csrftoken"\s+value="([^"]+)"', landing.text)
    assert m
    return m.group(1)


async def test_confirm_happy_path(datasette):
    from hot_tickets.models import get_match

    match_id = await _seed_match(datasette, "b-seed-1")
    cookies = await _login(datasette)
    csrf = await _csrf(datasette, cookies)
    resp = await datasette.client.post(
        f"/hot-tickets/matches/{match_id}/confirm",
        data={"csrftoken": csrf}, cookies=cookies, follow_redirects=False,
    )
    assert resp.status_code in (302, 303)
    db_path = Path(datasette.plugin_config("datasette-suggest-purchase")["suggest_db_path"])
    m = get_match(db_path, match_id)
    assert m.status == "confirmed"  # type: ignore[union-attr]
    assert m.sierra_hold_id  # type: ignore[union-attr]


async def test_confirm_hold_limit_keeps_pending(datasette):
    from hot_tickets.models import get_match

    match_id = await _seed_match(datasette, "b-hold-limit")
    cookies = await _login(datasette)
    csrf = await _csrf(datasette, cookies)
    resp = await datasette.client.post(
        f"/hot-tickets/matches/{match_id}/confirm",
        data={"csrftoken": csrf}, cookies=cookies, follow_redirects=False,
    )
    assert resp.status_code in (302, 303, 400)
    db_path = Path(datasette.plugin_config("datasette-suggest-purchase")["suggest_db_path"])
    m = get_match(db_path, match_id)
    assert m.status == "pending"  # type: ignore[union-attr]


async def test_confirm_duplicate_marks_dismissed(datasette):
    from hot_tickets.models import get_match

    match_id = await _seed_match(datasette, "b-dup")
    cookies = await _login(datasette)
    csrf = await _csrf(datasette, cookies)
    await datasette.client.post(
        f"/hot-tickets/matches/{match_id}/confirm",
        data={"csrftoken": csrf}, cookies=cookies, follow_redirects=False,
    )
    db_path = Path(datasette.plugin_config("datasette-suggest-purchase")["suggest_db_path"])
    m = get_match(db_path, match_id)
    assert m.status == "dismissed"  # type: ignore[union-attr]


async def test_confirm_no_items_marks_dismissed(datasette):
    from hot_tickets.models import get_match

    match_id = await _seed_match(datasette, "b-no-items")
    cookies = await _login(datasette)
    csrf = await _csrf(datasette, cookies)
    await datasette.client.post(
        f"/hot-tickets/matches/{match_id}/confirm",
        data={"csrftoken": csrf}, cookies=cookies, follow_redirects=False,
    )
    db_path = Path(datasette.plugin_config("datasette-suggest-purchase")["suggest_db_path"])
    m = get_match(db_path, match_id)
    assert m.status == "dismissed"  # type: ignore[union-attr]
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_errors.py -v
```

- [ ] **Step 3: Implement confirm route**

Append to `plugin.py`:

```python
from datasette_suggest_purchase.plugin import SierraClient
from hot_tickets.models import confirm_match, dismiss_match, get_match
from hot_tickets.sierra_ext import (
    DuplicateHold,
    HoldLimitReached,
    NoItemsAvailable,
    SierraUnavailable,
    place_hold,
)


def _require_own_match(db_path, actor, match_id):
    m = get_match(db_path, match_id)
    if m is None:
        return None
    if m.patron_record_id != int(actor["principal_id"]):
        return None
    return m


async def _sierra_client(datasette) -> SierraClient:
    cfg = datasette.plugin_config("datasette-suggest-purchase") or {}
    return SierraClient(
        cfg.get("sierra_api_base", "http://127.0.0.1:9009/iii/sierra-api"),
        cfg.get("sierra_client_key", ""),
        cfg.get("sierra_client_secret", ""),
    )


async def match_confirm(request, datasette):
    actor = _get_actor(request)
    if actor is None:
        return _redirect_to_patron_login(request)
    match_id = request.url_vars["id"]
    db_path = _db_path(datasette)
    m = _require_own_match(db_path, actor, match_id)
    if m is None:
        return Response.text("not found", status=404)
    if m.status != "pending":
        return Response.redirect("/hot-tickets/queue")

    # Resolve pickup location: sub's branch_code if set, else None (Sierra default).
    sub = get_subscription(db_path, m.subscription_id)
    pickup = sub.branch_code if sub else None

    client = await _sierra_client(datasette)
    try:
        result = await place_hold(
            client,
            patron_record_id=m.patron_record_id,
            bib_record_id=m.bib_record_id,
            pickup_location_code=pickup,
        )
    except DuplicateHold:
        dismiss_match(db_path, match_id)
        record_event(db_path, actor_id=f"patron:{actor['principal_id']}",
                     event_type="match_dismissed", match_id=match_id,
                     payload={"reason": "already_held"})
        return Response.redirect(f"/hot-tickets/queue?msg=already_held")
    except NoItemsAvailable:
        dismiss_match(db_path, match_id)
        record_event(db_path, actor_id=f"patron:{actor['principal_id']}",
                     event_type="match_dismissed", match_id=match_id,
                     payload={"reason": "no_items_available"})
        return Response.redirect(f"/hot-tickets/queue?msg=no_items")
    except HoldLimitReached:
        record_event(db_path, actor_id=f"patron:{actor['principal_id']}",
                     event_type="hold_failed", match_id=match_id,
                     payload={"reason": "hold_limit"})
        return Response.redirect(f"/hot-tickets/queue?msg=hold_limit")
    except SierraUnavailable:
        record_event(db_path, actor_id=f"patron:{actor['principal_id']}",
                     event_type="hold_failed", match_id=match_id,
                     payload={"reason": "sierra_unavailable"})
        return Response.redirect(f"/hot-tickets/queue?msg=sierra_down")

    confirm_match(db_path, match_id, sierra_hold_id=result.sierra_hold_id)
    record_event(db_path, actor_id=f"patron:{actor['principal_id']}",
                 event_type="hold_placed", match_id=match_id,
                 payload={"sierra_hold_id": result.sierra_hold_id})
    return Response.redirect(f"/hot-tickets/queue?msg=placed")


# Add to register_routes:
#   (r"^/hot-tickets/matches/(?P<id>[a-f0-9]+)/confirm$", match_confirm),
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_errors.py -v
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/plugin.py tests/integration/test_hot_tickets_errors.py
git commit -m "feat(hot-tickets): confirm route with typed Sierra error dispatch"
```

---

## Task 22: Dismiss route

**Files:**
- Modify: `src/hot_tickets/plugin.py`
- Test: extend `tests/integration/test_hot_tickets_queue_flow.py`

- [ ] **Step 1: Write the failing test**

Append to `tests/integration/test_hot_tickets_queue_flow.py`:

```python
async def test_dismiss_marks_match(datasette):
    from hot_tickets.models import get_match
    from pathlib import Path
    import re

    match_id = await _seed_match(datasette)
    cookies = await _login(datasette)
    queue = await datasette.client.get("/hot-tickets/queue", cookies=cookies)
    csrf = re.search(r'name="csrftoken"\s+value="([^"]+)"', queue.text).group(1)
    resp = await datasette.client.post(
        f"/hot-tickets/matches/{match_id}/dismiss",
        data={"csrftoken": csrf}, cookies=cookies, follow_redirects=False,
    )
    assert resp.status_code in (302, 303)
    db_path = Path(datasette.plugin_config("datasette-suggest-purchase")["suggest_db_path"])
    assert get_match(db_path, match_id).status == "dismissed"  # type: ignore[union-attr]
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_queue_flow.py -v -k dismiss
```

- [ ] **Step 3: Implement dismiss route**

Append to `plugin.py`:

```python
async def match_dismiss(request, datasette):
    actor = _get_actor(request)
    if actor is None:
        return _redirect_to_patron_login(request)
    match_id = request.url_vars["id"]
    db_path = _db_path(datasette)
    m = _require_own_match(db_path, actor, match_id)
    if m is None:
        return Response.text("not found", status=404)
    if m.status != "pending":
        return Response.redirect("/hot-tickets/queue")
    dismiss_match(db_path, match_id)
    record_event(
        db_path,
        actor_id=f"patron:{actor['principal_id']}",
        event_type="match_dismissed",
        match_id=match_id,
        payload={"reason": "patron_dismissed"},
    )
    return Response.redirect("/hot-tickets/queue?msg=dismissed")


# Add to register_routes:
#   (r"^/hot-tickets/matches/(?P<id>[a-f0-9]+)/dismiss$", match_dismiss),
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_queue_flow.py -v -k dismiss
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/plugin.py tests/integration/test_hot_tickets_queue_flow.py
git commit -m "feat(hot-tickets): patron dismiss route"
```

---

## Task 23: Staff escape-hatch admin route

**Files:**
- Modify: `src/hot_tickets/plugin.py`
- Test: extend `tests/integration/test_hot_tickets_permissions.py`

- [ ] **Step 1: Write the failing test**

Append to `tests/integration/test_hot_tickets_permissions.py`:

```python
async def _login_staff(datasette):
    """Use the existing staff login flow. Adjust username/password to match
    what's seeded in conftest if different."""
    resp = await datasette.client.post(
        "/suggest-purchase/staff-login",
        data={"username": "admin", "password": "admin"},
        follow_redirects=False,
    )
    return resp.cookies


async def test_staff_can_disable_subscription(datasette):
    from hot_tickets.models import create_subscription, get_subscription
    from pathlib import Path
    import re

    db_path = Path(datasette.plugin_config("datasette-suggest-purchase")["suggest_db_path"])
    sub_id = create_subscription(db_path, 100001, "author", "x", "X", "book", None, None)

    cookies = await _login_staff(datasette)
    landing = await datasette.client.get("/-/suggest-purchase", cookies=cookies)
    csrf = re.search(r'name="csrftoken"\s+value="([^"]+)"', landing.text).group(1)

    resp = await datasette.client.post(
        f"/-/hot-tickets/subscriptions/{sub_id}/disable",
        data={"csrftoken": csrf}, cookies=cookies, follow_redirects=False,
    )
    assert resp.status_code in (200, 302, 303)
    assert get_subscription(db_path, sub_id).status == "deleted"  # type: ignore[union-attr]


async def test_patron_cannot_use_staff_route(datasette):
    cookies = await _login_patron(datasette)
    resp = await datasette.client.post(
        "/-/hot-tickets/subscriptions/whatever/disable",
        data={"csrftoken": "x"}, cookies=cookies,
    )
    assert resp.status_code in (403, 404)


async def _login_patron(datasette):
    resp = await datasette.client.post(
        "/suggest-purchase/login",
        data={"barcode": "12345678901234", "pin": "1234"},
        follow_redirects=False,
    )
    return resp.cookies
```

- [ ] **Step 2: Run tests — verify failure**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_permissions.py -v -k staff
```

- [ ] **Step 3: Implement staff route**

Append to `plugin.py`:

```python
def _get_staff_actor(request) -> dict | None:
    actor = request.actor
    if not actor:
        return None
    if actor.get("principal_type") != "staff":
        return None
    return actor


async def staff_sub_disable(request, datasette):
    actor = _get_staff_actor(request)
    if actor is None:
        return Response.text("forbidden", status=403)
    sub_id = request.url_vars["id"]
    db_path = _db_path(datasette)
    sub = get_subscription(db_path, sub_id)
    if sub is None:
        return Response.text("not found", status=404)
    update_subscription_status(db_path, sub_id, "deleted")
    record_event(
        db_path,
        actor_id=f"staff:{actor.get('principal_id', 'unknown')}",
        event_type="sub_disabled_by_staff",
        subscription_id=sub_id,
    )
    return Response.redirect("/-/suggest-purchase")


# Add to register_routes:
#   (r"^/-/hot-tickets/subscriptions/(?P<id>[a-f0-9]+)/disable$", staff_sub_disable),
```

- [ ] **Step 4: Run tests — verify pass**

```bash
.venv/bin/pytest tests/integration/test_hot_tickets_permissions.py -v
```

- [ ] **Step 5: Commit**

```bash
git add src/hot_tickets/plugin.py tests/integration/test_hot_tickets_permissions.py
git commit -m "feat(hot-tickets): staff escape-hatch route to disable a sub"
```

---

## Task 24: Plugin config block in datasette.yaml

**Files:**
- Modify: `datasette.yaml`
- (Note: `datasette-quadlet.yaml` does not yet exist; it lands with the quadlet migration plan.
  When that plan executes, mirror this block into the new file.)

- [ ] **Step 1: Edit datasette.yaml**

In the `plugins:` block, add:

```yaml
plugins:
  # ... existing datasette-suggest-purchase entry ...
  hot-tickets:
    per_sub_match_cap: 10
    bootstrap_since: "2026-01-01T00:00:00Z"
    expiration_days: 14
    branches:
      - {code: "main", display_name: "Main"}
      # Add CHPL's actual branches here per spec §7.4. Placeholder until then.
```

- [ ] **Step 2: Verify YAML is valid**

```bash
.venv/bin/python -c "import yaml; yaml.safe_load(open('datasette.yaml'))"
```

Expected: no output, exit 0.

- [ ] **Step 3: Re-run the full test suite to catch any regression from config changes**

```bash
.venv/bin/pytest tests/ -q 2>&1 | tail -5
```

Expected: green.

- [ ] **Step 4: Commit**

```bash
git add datasette.yaml
git commit -m "chore(hot-tickets): add plugin config block to datasette.yaml"
```

---

## Task 25: Quadlet units (matcher + expire)

**Files:**
- Create: `deploy/quadlet/hot-tickets-matcher.container`
- Create: `deploy/quadlet/hot-tickets-matcher.timer`
- Create: `deploy/quadlet/hot-tickets-expire.container`
- Create: `deploy/quadlet/hot-tickets-expire.timer`

(No tests — these are systemd unit files. They are written here but not installed; the quadlet-migration plan handles install. Verify syntax via the quadlet generator dry-run if available.)

- [ ] **Step 1: Write matcher.container**

Create `deploy/quadlet/hot-tickets-matcher.container`:

```ini
[Unit]
Description=Hot Tickets matcher — poll Sierra new acquisitions, queue matches
After=network-online.target
Wants=network-online.target

[Container]
Image=localhost/suggest-purchase:latest
ContainerName=hot-tickets-matcher
Volume=%h/.local/share/suggest-purchase:/data:Z
EnvironmentFile=%h/.config/suggest-purchase/env
Exec=uv run python -m hot_tickets --match --config datasette-quadlet.yaml --db /data/suggest_purchase.db --once

[Service]
Type=oneshot
```

- [ ] **Step 2: Write matcher.timer**

Create `deploy/quadlet/hot-tickets-matcher.timer`:

```ini
[Unit]
Description=Run Hot Tickets matcher every 30 minutes
Requires=hot-tickets-matcher.service

[Timer]
OnBootSec=3min
OnUnitActiveSec=30min
Unit=hot-tickets-matcher.service
AccuracySec=30s
Persistent=true

[Install]
WantedBy=timers.target
```

- [ ] **Step 3: Write expire.container**

Create `deploy/quadlet/hot-tickets-expire.container`:

```ini
[Unit]
Description=Hot Tickets expiration sweep — DB hygiene, no Sierra
After=network-online.target

[Container]
Image=localhost/suggest-purchase:latest
ContainerName=hot-tickets-expire
Volume=%h/.local/share/suggest-purchase:/data:Z
EnvironmentFile=%h/.config/suggest-purchase/env
Exec=uv run python -m hot_tickets --expire --config datasette-quadlet.yaml --db /data/suggest_purchase.db

[Service]
Type=oneshot
```

- [ ] **Step 4: Write expire.timer**

Create `deploy/quadlet/hot-tickets-expire.timer`:

```ini
[Unit]
Description=Run Hot Tickets expiration sweep daily
Requires=hot-tickets-expire.service

[Timer]
OnCalendar=daily
Unit=hot-tickets-expire.service
Persistent=true

[Install]
WantedBy=timers.target
```

- [ ] **Step 5: Commit**

```bash
git add deploy/quadlet/hot-tickets-matcher.container \
        deploy/quadlet/hot-tickets-matcher.timer \
        deploy/quadlet/hot-tickets-expire.container \
        deploy/quadlet/hot-tickets-expire.timer
git commit -m "feat(hot-tickets): quadlet units for matcher (30min) + expire (daily)"
```

---

## Task 26: Update CLAUDE.md and README.md

**Files:**
- Modify: `CLAUDE.md`
- Modify: `README.md`

- [ ] **Step 1: Update CLAUDE.md**

In `## Project Status` → `What works`, add a bullet:

```markdown
- **Hot Tickets MVP:** Patron subscriptions (author/subject + format + optional branch),
  matcher pipeline, queue with stage-and-confirm, expiration sweep.
```

In `## Project Structure`, after the `suggest_a_bot/` block, add:

```
src/hot_tickets/             # Hot Tickets — standing-subscription + hold-staging
    __init__.py              # Plugin entrypoint (Datasette discovers via pyproject)
    plugin.py                # Routes + Datasette hooks
    models.py                # Subscriptions, Matches, Runs, Events + DB ops
    matcher.py               # MatchingEngine, Persister, MatcherRun pipeline
    sierra_ext.py            # SierraClient extensions + NewAcquisitionsSource
    normalize.py             # Author/subject canonicalization
    formats.py               # Sierra materialType ↔ friendly format code mapping
    run.py                   # CLI: --match | --expire
    templates/               # Jinja templates: landing, sub form, queue, match card
    migrations/0007_hot_tickets_schema.sql
```

In `## Current Sprint`, add a row:

| Task | Status | Description |
|------|--------|-------------|
| **Hot Tickets MVP** | ✅ | Standing subscriptions + auto-staged holds, behind 1-click confirm |

- [ ] **Step 2: Update README.md**

Add a Hot Tickets section to the feature list — keep tone user-facing.

- [ ] **Step 3: Run the full test suite once**

```bash
.venv/bin/pytest tests/ -q 2>&1 | tail -3
```

Expected: all green.

- [ ] **Step 4: Commit**

```bash
git add CLAUDE.md README.md
git commit -m "docs(hot-tickets): update CLAUDE.md + README.md"
```

---

## Task 27: End-to-end smoke test

**Files:** none (manual verification + final test-suite run)

- [ ] **Step 1: Run the full test suite**

```bash
.venv/bin/pytest tests/ -v 2>&1 | tail -10
```

Expected: all tests pass. Final count: 335 baseline + ~30 new = ~365 passing.

- [ ] **Step 2: Manual end-to-end check**

In one terminal:

```bash
.venv/bin/python scripts/fake_sierra.py --port 9009
```

In another:

```bash
.venv/bin/python scripts/init_db.py --db suggest_purchase.db
.venv/bin/datasette suggest_purchase.db --config datasette.yaml --host 127.0.0.1 --port 8001
```

In a browser, walk the flow:

1. Visit `http://127.0.0.1:8001/suggest-purchase`, log in as `12345678901234 / 1234`.
2. Visit `http://127.0.0.1:8001/hot-tickets/subscriptions/new`.
3. Create a sub: axis=Author, value=`Stephen King`, format=Book, branch=Any.
4. Confirm it lands on `/hot-tickets` landing with the sub listed.
5. Run the matcher CLI:
   ```bash
   .venv/bin/python -m hot_tickets --match --config datasette.yaml \
       --db suggest_purchase.db --once
   ```
6. Visit `/hot-tickets/queue` — see the seeded match cards.
7. Click Confirm on one — should land back at /queue with `?msg=placed`.
8. Inspect the audit table via Datasette UI: `http://127.0.0.1:8001/suggest_purchase/hot_ticket_events`.

If any step fails, the relevant task's tests should have caught it — bisect with git to find the regression.

- [ ] **Step 3: Cleanup**

Stop the dev server and fake-sierra (Ctrl-C). Move on.

---

## Out of scope (callouts for future plans)

- **Quadlet install.** The unit files exist on disk but installation is the quadlet-migration plan's responsibility. Until then, run the timers as plain user systemd timers or invoke the CLI directly during dev.
- **Real-Sierra `NewAcquisitionsSource`.** Once §7 research items resolve, implement `SierraNewAcquisitionsSource` parallel to the Fake impl. Same protocol, no caller changes.
- **Email / SMS notifications.** Out of MVP. Add when there's a clear patron-engagement need.
- **Semantic matching (M2), reading-history (M3), curated stable (M4).** Each layers onto the same `MatchingEngine` / `NewAcquisitionsSource` plumbing.
- **Hot Tickets staff dashboard.** Datasette table views are enough for MVP. Build a dedicated dashboard only after staff actually surface a pain point.

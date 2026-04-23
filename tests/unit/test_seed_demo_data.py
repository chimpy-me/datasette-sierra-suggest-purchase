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

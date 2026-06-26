"""Tests for the hub-pull contribution feed (Task 1: leaf side).

Tests the public discovery doc and token-gated keyset feed over
purchase_requests. The hub owns the high-water feed_seq; the leaf
tracks no drain state.
"""

import sqlite3

import pytest
from datasette.app import Datasette

from datasette_suggest_purchase.migrations import run_migrations


@pytest.fixture
def feed_datasette(tmp_path):
    """Datasette with feed config + two seeded purchase_requests rows."""
    db_file = tmp_path / "feed_test.db"
    run_migrations(db_file, verbose=False)

    # Seed two rows; the trigger stamps feed_seq = rowid after each insert.
    conn = sqlite3.connect(str(db_file))
    try:
        conn.execute(
            "INSERT INTO purchase_requests "
            "(request_id, created_ts, patron_record_id, raw_query, status) "
            "VALUES (?, ?, ?, ?, ?)",
            ("req-001", "2026-06-01T10:00:00Z", 100001, "A great book", "new"),
        )
        conn.execute(
            "INSERT INTO purchase_requests "
            "(request_id, created_ts, patron_record_id, raw_query, status) "
            "VALUES (?, ?, ?, ?, ?)",
            ("req-002", "2026-06-02T11:00:00Z", 100002, "Another title", "new"),
        )
        conn.commit()
    finally:
        conn.close()

    return Datasette(
        [str(db_file)],
        config={
            "plugins": {
                "datasette-suggest-purchase": {
                    "sierra_api_base": "http://fake-sierra:9009/iii/sierra-api",
                    "sierra_client_key": "test_key",
                    "sierra_client_secret": "test_secret",
                    "suggest_db_path": str(db_file),
                    "suggest_leaf_id": "branch-main",
                    "suggest_feed_token": "test-token",
                    "suggest_cadence_seconds": 300,
                }
            },
        },
    )


async def _get(ds, path, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return await ds.client.get(path, headers=headers)


@pytest.mark.asyncio
async def test_well_known_discovery_is_public_and_pii_free(feed_datasette):
    resp = await _get(feed_datasette, "/.well-known/suggestions")
    assert resp.status_code == 200
    doc = resp.json()
    assert doc["schema_version"] == 1
    assert doc["leaf_id"] == "branch-main"
    assert doc["feed_url"] == "/.well-known/suggestions/feed"
    assert "cadence_seconds" in doc
    assert "patron_record_id" not in resp.text
    assert set(doc.keys()) == {"schema_version", "cadence_seconds", "leaf_id", "feed_url"}


@pytest.mark.asyncio
async def test_feed_requires_token(feed_datasette):
    resp = await _get(feed_datasette, "/.well-known/suggestions/feed?since=0")
    assert resp.status_code == 401
    resp = await _get(feed_datasette, "/.well-known/suggestions/feed?since=0", token="wrong")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_feed_keyset_paging_and_shape(feed_datasette):
    # two rows seeded by the fixture, feed_seq 1 and 2
    resp = await _get(feed_datasette, "/.well-known/suggestions/feed?since=0&limit=1", token="test-token")
    assert resp.status_code == 200
    page = resp.json()
    assert page["leaf_id"] == "branch-main"
    assert len(page["rows"]) == 1
    row = page["rows"][0]
    assert set(row) == {"suggestion_id", "feed_seq", "submitted_at",
                        "patron_record_id", "raw_query", "format_preference",
                        "patron_notes", "leaf_id"}
    assert page["next_since"] == row["feed_seq"]
    # next page resumes after the cursor
    resp2 = await _get(feed_datasette,
                       f"/.well-known/suggestions/feed?since={page['next_since']}&limit=10",
                       token="test-token")
    rows2 = resp2.json()["rows"]
    assert len(rows2) == 1
    assert rows2[0]["feed_seq"] > row["feed_seq"]
    # draining past the end is empty + null cursor
    resp3 = await _get(feed_datasette,
                       f"/.well-known/suggestions/feed?since={rows2[0]['feed_seq']}",
                       token="test-token")
    assert resp3.json()["rows"] == []
    assert resp3.json()["next_since"] is None

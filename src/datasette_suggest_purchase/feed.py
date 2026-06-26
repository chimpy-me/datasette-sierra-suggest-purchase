"""Hub-pull contribution feed: a public discovery doc + a token-gated keyset
feed over purchase_requests. The leaf tracks no drain state — the hub owns the
high-water feed_seq and asks for rows with feed_seq > since."""
from __future__ import annotations

import hmac
import sqlite3

from datasette.utils.asgi import Response

from datasette_suggest_purchase.plugin import get_db_path, get_plugin_config

SCHEMA_VERSION = 1
DEFAULT_CADENCE_SECONDS = 300
DEFAULT_LIMIT = 500
MAX_LIMIT = 2000

# Exactly the PII-minimal projection that may leave the leaf.
_FEED_COLUMNS = (
    "feed_seq", "request_id", "created_ts", "patron_record_id",
    "raw_query", "format_preference", "patron_notes",
)


def _leaf_id(datasette) -> str:
    return get_plugin_config(datasette).get("suggest_leaf_id", "leaf-unknown")


def _token_ok(request, datasette) -> bool:
    expected = get_plugin_config(datasette).get("suggest_feed_token")
    if not expected:
        return False
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        return False
    return hmac.compare_digest(auth[len("Bearer "):], str(expected))


async def well_known_suggestions(request, datasette) -> Response:
    cadence = get_plugin_config(datasette).get(
        "suggest_cadence_seconds", DEFAULT_CADENCE_SECONDS
    )
    return Response.json({
        "schema_version": SCHEMA_VERSION,
        "cadence_seconds": int(cadence),
        "leaf_id": _leaf_id(datasette),
        "feed_url": "/.well-known/suggestions/feed",
    })


async def suggestions_feed(request, datasette) -> Response:
    if not _token_ok(request, datasette):
        return Response.json({"error": "unauthorized"}, status=401)
    try:
        since = int(request.args.get("since", "0"))
    except ValueError:
        since = 0
    try:
        limit = min(int(request.args.get("limit", DEFAULT_LIMIT)), MAX_LIMIT)
    except ValueError:
        limit = DEFAULT_LIMIT

    leaf_id = _leaf_id(datasette)
    db_path = str(get_db_path(datasette))
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.execute(
            f"SELECT {', '.join(_FEED_COLUMNS)} FROM purchase_requests "
            "WHERE feed_seq > ? ORDER BY feed_seq ASC LIMIT ?",
            (since, limit),
        )
        rows = []
        for r in cur.fetchall():
            rows.append({
                "suggestion_id": r["request_id"],
                "feed_seq": r["feed_seq"],
                "submitted_at": r["created_ts"],
                "patron_record_id": r["patron_record_id"],
                "raw_query": r["raw_query"],
                "format_preference": r["format_preference"],
                "patron_notes": r["patron_notes"],
                "leaf_id": leaf_id,
            })
    finally:
        conn.close()

    next_since = rows[-1]["feed_seq"] if rows else None
    return Response.json({
        "leaf_id": leaf_id,
        "schema_version": SCHEMA_VERSION,
        "rows": rows,
        "next_since": next_since,
    })

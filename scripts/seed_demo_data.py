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
        "https://www.amazon.com/dp/9780593686867",
    ),
]


def seed(db_path: Path) -> None:
    """Clear previous demo rows and insert the 5 curated requests."""
    conn = sqlite3.connect(db_path)
    try:
        # Idempotency: wipe any prior demo rows (and their events).
        demo_ids = [
            row[0]
            for row in conn.execute(
                "SELECT request_id FROM purchase_requests WHERE request_id LIKE 'demo:%'"
            )
        ]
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
        "--db",
        type=Path,
        default=Path("suggest_purchase.db"),
        help="Path to suggest_purchase.db",
    )
    args = parser.parse_args()
    if not args.db.exists():
        raise SystemExit(f"DB not found: {args.db}. Run scripts/init_db.py first.")
    seed(args.db)
    print(f"Seeded {len(DEMO_REQUESTS)} demo requests into {args.db}")


if __name__ == "__main__":
    main()

-- Migration 0007: Add monotonic feed cursor to purchase_requests
-- Adds a durable monotonic feed cursor to purchase_requests so the hub
-- suggestions-collector can keyset-page the outbox. purchase_requests is
-- append-only (never deleted), so mirroring rowid is stable.

ALTER TABLE purchase_requests ADD COLUMN feed_seq INTEGER;

-- Backfill existing rows in insertion order.
UPDATE purchase_requests SET feed_seq = rowid;

CREATE INDEX IF NOT EXISTS idx_purchase_requests_feed_seq
    ON purchase_requests(feed_seq);

-- New rows: stamp feed_seq = rowid after insert (rowid is monotonic for appends).
CREATE TRIGGER IF NOT EXISTS trg_purchase_requests_feed_seq
AFTER INSERT ON purchase_requests
BEGIN
    UPDATE purchase_requests SET feed_seq = NEW.rowid
    WHERE request_id = NEW.request_id;
END;

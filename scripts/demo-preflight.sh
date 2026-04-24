#!/bin/bash
# Demo preflight: idempotent, single-command bring-up for the tailnet demo.
#
# Produces:
#   - Fresh suggest_purchase.db with 5 curated demo requests, bot-processed.
#   - fake_sierra.py running on 127.0.0.1:9009.
#   - datasette running on 127.0.0.1:8001.
#   - tailscale serve fronting https://ray-desktop-ts.tail32b82.ts.net/ -> :8001.
#
# Usage: STAFF_ADMIN_PASSWORD=... ./scripts/demo-preflight.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

LOG_DIR="$PROJECT_DIR/.demo-logs"
mkdir -p "$LOG_DIR"

: "${STAFF_ADMIN_PASSWORD:?STAFF_ADMIN_PASSWORD must be set in the environment before running preflight}"

# Kill any process listening on a given TCP port. Quiet when none found.
kill_port() {
  local port="$1"
  local pids
  pids="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
  if [ -n "$pids" ]; then
    # shellcheck disable=SC2086
    kill $pids 2>/dev/null || true
    sleep 1
    pids="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
    if [ -n "$pids" ]; then
      # shellcheck disable=SC2086
      kill -9 $pids 2>/dev/null || true
    fi
  fi
}

echo "=== Demo preflight ==="

# 1. Stop anything holding the DB or ports so we start clean.
echo "[1/7] Stopping any running Datasette / fake Sierra..."
kill_port 8001
kill_port 9009

# 2. Reset DB and seed curated demo data.
echo "[2/7] Resetting DB and seeding demo data..."
rm -f suggest_purchase.db
uv run python scripts/init_db.py --db suggest_purchase.db >/dev/null
uv run python scripts/seed_demo_data.py --db suggest_purchase.db

# 3. Start fake Sierra.
echo "[3/7] Starting fake Sierra on :9009..."
nohup uv run python scripts/fake_sierra.py --port 9009 \
  > "$LOG_DIR/fake_sierra.log" 2>&1 &
sleep 1
echo "     log: $LOG_DIR/fake_sierra.log"

# 4. Start Datasette.
# NOTE: invoke via `.venv/bin/python -m datasette`, not `.venv/bin/datasette`
# or `uv run datasette` — the console-script shebang is stale on this host
# (points at a prior checkout path) and will fail.
echo "[4/7] Starting Datasette on :8001..."
export SIERRA_API_BASE="http://127.0.0.1:9009/iii/sierra-api"
export SIERRA_CLIENT_KEY="dev_key"
export SIERRA_CLIENT_SECRET="dev_secret"
nohup .venv/bin/python -m datasette suggest_purchase.db \
  --config datasette.yaml --host 127.0.0.1 --port 8001 \
  > "$LOG_DIR/datasette.log" 2>&1 &
sleep 2
echo "     log: $LOG_DIR/datasette.log"

# 5. Run the bot once so staff view opens onto enriched data.
echo "[5/7] Running suggest-a-bot once..."
.venv/bin/python -m suggest_a_bot --db suggest_purchase.db --once \
  > "$LOG_DIR/bot.log" 2>&1
echo "     log: $LOG_DIR/bot.log"

# 6. Tailscale serve (modern syntax: `tailscale serve --bg <port>`).
echo "[6/7] Configuring tailscale serve..."
tailscale serve --bg 8001 >/dev/null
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
.venv/bin/python - <<'PY'
import sqlite3
conn = sqlite3.connect("suggest_purchase.db")
rows = conn.execute(
    "SELECT request_id, COALESCE(catalog_match,'?'), substr(raw_query, 1, 60) "
    "FROM purchase_requests ORDER BY created_ts"
).fetchall()
for rid, match, q in rows:
    print(f"    {rid}  [{match}]  {q}")
PY
echo ""
echo "  Logs: $LOG_DIR/"
echo "  Teardown: ./scripts/demo-teardown.sh"

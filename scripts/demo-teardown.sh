#!/bin/bash
# Tear down the demo: stop Datasette, fake Sierra, and tailscale serve.
#
# Usage: ./scripts/demo-teardown.sh

set -uo pipefail  # no -e: best-effort shutdown, keep going on errors

# Kill any process listening on a given TCP port. Echoes status.
stop_port() {
  local label="$1"
  local port="$2"
  local pids
  pids="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
  if [ -z "$pids" ]; then
    echo "     $label: not running"
    return
  fi
  # shellcheck disable=SC2086
  kill $pids 2>/dev/null || true
  sleep 1
  pids="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
  if [ -n "$pids" ]; then
    # shellcheck disable=SC2086
    kill -9 $pids 2>/dev/null || true
  fi
  echo "     $label: stopped"
}

echo "=== Demo teardown ==="

echo "[1/3] Stopping Datasette (:8001)..."
stop_port "datasette" 8001

echo "[2/3] Stopping fake Sierra (:9009)..."
stop_port "fake-sierra" 9009

echo "[3/3] Resetting tailscale serve..."
tailscale serve reset && echo "     reset"

echo ""
echo "Demo stopped. To bring back up: ./scripts/demo-preflight.sh"

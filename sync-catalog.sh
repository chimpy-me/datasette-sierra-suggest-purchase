#!/usr/bin/env bash
# sync-catalog.sh — copy the freshly built catalog holdings SQLite from the
# chimpy-lake consumer into the leaf repo root as catalog_holdings.sqlite so
# the local datasette server (and future container builds) can resolve
# catalog_mart_path = "catalog_holdings.sqlite".
#
# The file is gitignored (catalog_holdings.sqlite*) and must NEVER be committed.
#
# Usage:
#   ./sync-catalog.sh                        # plain copy (default)
#   SRC=/custom/path/to/mart.sqlite ./sync-catalog.sh
#
# Note: a --gzip variant would write catalog_holdings.sqlite.gz instead;
# if adopted, update datasette.yaml's catalog_mart_path to a temp gunzip path
# and add a gunzip step to the container/service start command. The plain-copy
# approach is simpler for the dev/demo server, which uses the file directly.

set -euo pipefail

SRC="${SRC:-$HOME/chimpy-lake/consumers/catalog_holdings_datasette/catalog_holdings.sqlite}"
HERE="$(dirname "$(readlink -f "$0")")"
DEST="$HERE/catalog_holdings.sqlite"

if [[ ! -r "$SRC" ]]; then
  echo "ERROR: mart not found at $SRC" >&2
  echo "       Run the consumer build-sqlite.sh first, or set SRC=<path>." >&2
  exit 1
fi

echo "Copying mart..."
cp "$SRC" "$DEST"
echo "Done: $(du -h "$DEST" | cut -f1) -> $DEST"
echo "datasette.yaml catalog_mart_path = \"catalog_holdings.sqlite\" will resolve from the repo root."

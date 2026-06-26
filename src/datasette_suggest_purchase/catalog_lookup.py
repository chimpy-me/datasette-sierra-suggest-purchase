"""Instant local catalog dedup for the submit page.

FTS the bundled holdings mart and report whether CHPL likely already owns the
typed title.  Offline-tolerant — if no mart is configured it returns empty hits
rather than erroring the submission flow.

Route: GET /-/suggest-purchase/catalog-lookup?q=<text>
Response: {"hits": [{title, author, copies, available_copies, editions}], "owned": bool}
"""
from __future__ import annotations

import logging
import sqlite3

from datasette.utils.asgi import Response

from datasette_suggest_purchase.mart_catalog import MartCatalogClient
from datasette_suggest_purchase.plugin import get_catalog_mart_path

log = logging.getLogger(__name__)

MAX_HITS = 5


async def catalog_lookup(request, datasette) -> Response:
    q = (request.args.get("q") or "").strip()
    mart = get_catalog_mart_path(datasette)
    if not q or not mart:
        return Response.json({"hits": [], "owned": False})
    # Broken-mart guard: if the configured mart file is missing or corrupt, degrade
    # gracefully to empty hits (HTTP 200) rather than bubbling a 500 to the patron.
    try:
        client = MartCatalogClient(mart)
        resp = await client.search_by_title_author(title=q, limit=MAX_HITS)
    except (sqlite3.Error, OSError) as exc:
        log.warning("catalog_lookup: mart unavailable at %r — %s", mart, exc)
        return Response.json({"hits": [], "owned": False})
    hits = []
    for bib in resp["entries"]:
        hits.append(
            {
                "title": bib["title"],
                "author": bib["author"],
                "copies": bib.get("_copies", 0),
                "available_copies": bib.get("_available", 0),
                "editions": None,
            }
        )
    return Response.json({"hits": hits, "owned": bool(hits)})

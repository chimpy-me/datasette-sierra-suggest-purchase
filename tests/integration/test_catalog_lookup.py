"""Integration tests for the catalog-lookup route (Task C1)."""

import pytest
from datasette.app import Datasette


@pytest.mark.asyncio
async def test_catalog_lookup_returns_hits(holdings_mart):
    ds = Datasette(
        memory=True,
        metadata={
            "plugins": {
                "datasette-suggest-purchase": {"catalog_mart_path": holdings_mart}
            }
        },
    )
    await ds.invoke_startup()
    r = await ds.client.get("/-/suggest-purchase/catalog-lookup?q=dune+herbert")
    assert r.status_code == 200
    body = r.json()
    assert body["owned"] is True
    assert body["hits"][0]["title"] == "Dune"
    assert body["hits"][0]["available_copies"] == 2


@pytest.mark.asyncio
async def test_catalog_lookup_no_mart_is_graceful():
    ds = Datasette(
        memory=True,
        metadata={"plugins": {"datasette-suggest-purchase": {}}},
    )
    await ds.invoke_startup()
    r = await ds.client.get("/-/suggest-purchase/catalog-lookup?q=dune")
    assert r.status_code == 200
    assert r.json() == {"hits": [], "owned": False}


@pytest.mark.asyncio
async def test_catalog_lookup_pathological_query_is_graceful(holdings_mart):
    """A query that reduces to zero FTS tokens must return empty hits, not 500."""
    ds = Datasette(
        memory=True,
        metadata={
            "plugins": {
                "datasette-suggest-purchase": {"catalog_mart_path": holdings_mart}
            }
        },
    )
    await ds.invoke_startup()
    # Only double-quotes and whitespace — _fts_escape would return "" → SQLite error
    r = await ds.client.get('/-/suggest-purchase/catalog-lookup?q=%22%22%20%22%22')
    assert r.status_code == 200
    assert r.json() == {"hits": [], "owned": False}


@pytest.mark.asyncio
async def test_catalog_lookup_empty_query_is_graceful(holdings_mart):
    """An empty q param must return empty hits gracefully."""
    ds = Datasette(
        memory=True,
        metadata={
            "plugins": {
                "datasette-suggest-purchase": {"catalog_mart_path": holdings_mart}
            }
        },
    )
    await ds.invoke_startup()
    r = await ds.client.get("/-/suggest-purchase/catalog-lookup?q=")
    assert r.status_code == 200
    assert r.json() == {"hits": [], "owned": False}


@pytest.mark.asyncio
async def test_catalog_lookup_missing_mart_degrades_gracefully(tmp_path):
    """A configured-but-missing mart file must return 200 + empty hits, not 500.

    This is the broken-mart guard (Task C3): if catalog_mart_path is set but
    the file doesn't exist (or is corrupt), the route degrades gracefully so
    the patron submission flow is never blocked by a bad deploy artifact.
    """
    nonexistent = str(tmp_path / "does_not_exist.sqlite")
    ds = Datasette(
        memory=True,
        metadata={
            "plugins": {
                "datasette-suggest-purchase": {"catalog_mart_path": nonexistent}
            }
        },
    )
    await ds.invoke_startup()
    r = await ds.client.get("/-/suggest-purchase/catalog-lookup?q=anything")
    assert r.status_code == 200
    assert r.json() == {"hits": [], "owned": False}

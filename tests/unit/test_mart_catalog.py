import pytest

from datasette_suggest_purchase.mart_catalog import MartCatalogClient


@pytest.mark.asyncio
async def test_isbn_hit_returns_sierra_shape(holdings_mart):
    c = MartCatalogClient(holdings_mart)
    r = await c.search_by_isbn("978-0-441-01359-3")  # dashes tolerated
    assert r["total"] == 1
    bib = r["entries"][0]
    assert bib["id"] == "W-DUNE"
    assert bib["title"] == "Dune"
    assert "9780441013593" in bib["isbn"]


@pytest.mark.asyncio
async def test_isbn_miss_is_empty(holdings_mart):
    c = MartCatalogClient(holdings_mart)
    r = await c.search_by_isbn("0000000000000")
    assert r["total"] == 0 and r["entries"] == []


@pytest.mark.asyncio
async def test_title_author_fts(holdings_mart):
    c = MartCatalogClient(holdings_mart)
    r = await c.search_by_title_author(title="dune", author="herbert")
    assert r["entries"][0]["id"] == "W-DUNE"


@pytest.mark.asyncio
async def test_availability_counts_exact(holdings_mart):
    c = MartCatalogClient(holdings_mart)
    items = (await c.get_item_availability(["W-DUNE"]))["entries"]
    assert len(items) == 4
    assert sum(1 for i in items if i["status"]["code"] == "-") == 2

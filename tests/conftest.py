"""Shared pytest fixtures for suggest-a-purchase tests."""

import sqlite3

import pytest
from datasette.app import Datasette

from datasette_suggest_purchase.migrations import run_migrations


@pytest.fixture
def holdings_mart(tmp_path):
    """A tiny catalog holdings SQLite in the Phase-A schema."""
    p = tmp_path / "catalog_holdings.sqlite"
    s = sqlite3.connect(p)
    s.execute(
        "create table works(work_key text, title text, author text, "
        "first_pub_year int, formats text, editions int, copies int, available_copies int)"
    )
    s.execute(
        "insert into works values "
        "('W-DUNE','Dune','Herbert, Frank',1965,'a',2,4,2),"
        "('W-PAM','Obscure Pamphlet','Nobody',2001,'a',1,1,0)"
    )
    s.execute("create table work_isbn(isbn text, work_key text)")
    s.execute(
        "insert into work_isbn values ('9780441172719','W-DUNE'),('9780441013593','W-DUNE')"
    )
    s.execute("create index idx_work_isbn on work_isbn(isbn)")
    s.execute(
        "create virtual table works_fts using fts5"
        "(title, author, content='works', content_rowid='rowid')"
    )
    s.execute("insert into works_fts(rowid,title,author) select rowid,title,author from works")
    s.commit()
    s.close()
    return str(p)


@pytest.fixture
def db_path(tmp_path):
    """Create a temporary database with full schema via migrations.

    This is the canonical way to get a test database - uses the same
    migration system as production.
    """
    db_file = tmp_path / "test_suggest.db"
    run_migrations(db_file, verbose=False)
    return db_file


@pytest.fixture
def datasette(db_path):
    """Create a Datasette instance with the plugin configured.

    Uses config= (not metadata=) for Datasette v1 compatibility.
    Includes database permissions (staff-only access to tables).
    """
    db_name = db_path.stem

    return Datasette(
        [str(db_path)],
        config={
            # Database permissions - staff only access to data tables
            "databases": {
                db_name: {
                    "allow": {"principal_type": "staff"},
                    "tables": {
                        "purchase_requests": {"allow": {"principal_type": "staff"}},
                    },
                }
            },
            "plugins": {
                "datasette-suggest-purchase": {
                    "sierra_api_base": "http://fake-sierra:9009/iii/sierra-api",
                    "sierra_client_key": "test_key",
                    "sierra_client_secret": "test_secret",
                    "suggest_db_path": str(db_path),
                }
            },
        },
    )

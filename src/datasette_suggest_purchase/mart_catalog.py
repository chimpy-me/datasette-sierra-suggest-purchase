"""Mart-backed catalog client: a duck-typed twin of SierraClient's catalog methods
that answers from the bundled work-level holdings SQLite (Phase A) via FTS + the
exact-ISBN map. No network, no Sierra. Returns Sierra-shaped dicts so the unchanged
suggest_a_bot.catalog.CatalogSearcher consumes it as-is.
"""
from __future__ import annotations

import sqlite3
from urllib.parse import quote as _url_quote


def _fts_escape(text: str) -> str:
    # Quote each token to neutralise FTS5 operators; AND the tokens together.
    toks = [t for t in text.replace('"', " ").split() if t]
    return " ".join(f'"{t}"' for t in toks)


class MartCatalogClient:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def _con(self) -> sqlite3.Connection:
        # Percent-encode the path so spaces and other special characters in the
        # filesystem path don't break the SQLite URI.  Forward-slashes are safe.
        uri = "file:{}?mode=ro".format(_url_quote(str(self.db_path), safe="/"))
        con = sqlite3.connect(uri, uri=True)
        con.row_factory = sqlite3.Row
        return con

    def _work_to_bib(self, row: sqlite3.Row, isbns: list[str]) -> dict:
        return {
            "id": row["work_key"],
            "title": row["title"],
            "author": row["author"],
            "isbn": isbns,
            "publishYear": row["first_pub_year"],
            "materialType": {"code": row["formats"], "value": row["formats"]},
            # carried for get_item_availability to synthesise exact counts:
            "_copies": row["copies"],
            "_available": row["available_copies"],
        }

    def _isbns_for(self, con: sqlite3.Connection, work_key: str) -> list[str]:
        return [r[0] for r in con.execute(
            "select isbn from work_isbn where work_key=?", (work_key,)
        )]

    async def search_by_isbn(self, isbn: str, limit: int = 10) -> dict:
        clean = isbn.replace("-", "").strip()
        con = self._con()
        try:
            wk = con.execute(
                "select work_key from work_isbn where isbn=?", (clean,)
            ).fetchone()
            if not wk:
                return {"total": 0, "start": 0, "entries": []}
            row = con.execute(
                "select * from works where work_key=?", (wk[0],)
            ).fetchone()
            bib = self._work_to_bib(row, self._isbns_for(con, wk[0]))
            return {"total": 1, "start": 0, "entries": [bib]}
        finally:
            con.close()

    async def search_by_title_author(
        self, title: str | None = None, author: str | None = None, limit: int = 10
    ) -> dict:
        terms = " ".join(t for t in (title, author) if t)
        if not terms.strip():
            return {"total": 0, "start": 0, "entries": []}
        fts_query = _fts_escape(terms)
        if not fts_query:
            # All input tokens were FTS5 special chars (e.g. only double-quotes);
            # an empty MATCH string raises OperationalError — return empty instead.
            return {"total": 0, "start": 0, "entries": []}
        con = self._con()
        try:
            rows = con.execute(
                "select w.* from works_fts f join works w on w.rowid=f.rowid "
                "where works_fts match ? order by rank limit ?",
                (fts_query, limit),
            ).fetchall()
            entries = [
                self._work_to_bib(r, self._isbns_for(con, r["work_key"])) for r in rows
            ]
            return {"total": len(entries), "start": 0, "entries": entries}
        finally:
            con.close()

    async def get_item_availability(self, bib_ids: list, limit: int = 50) -> dict:
        """Synthesise item rows so the bot's available/total counts are exact.

        bib_ids here are work_keys (the bib['id'] we returned).
        The bot counts available copies via ``status.code == "-"`` so we emit
        exactly ``available_copies`` available items and ``copies - available_copies``
        checked-out items per work.
        """
        con = self._con()
        try:
            entries: list[dict] = []
            for wk in bib_ids:
                row = con.execute(
                    "select copies, available_copies from works where work_key=?",
                    (wk,),
                ).fetchone()
                if not row:
                    continue
                copies, avail = row["copies"], row["available_copies"]
                entries += [{"status": {"code": "-", "display": "Available"}}] * avail
                entries += [
                    {"status": {"code": "o", "display": "Checked out"}}
                ] * (copies - avail)
            return {"entries": entries}
        finally:
            con.close()

#!/usr/bin/env python3
"""Capture the 5 presentation demo screenshots via a single Playwright session.

Unlike the older shot-scraper script (scripts/capture_screenshots.sh), this drives
ONE browser context through the real login flows, so the signed `ds_actor` session
cookie persists across the patron (login -> submit -> my-requests) and staff
(login -> table -> detail) navigations. Output is consistent: fixed viewport width
+ device_scale_factor=2 (retina).

Prereqs:
  - playwright python package in the venv:  uv pip install playwright
  - a Chromium binary (this reuses the cached one; see CHROME_PATH default)
  - the demo server running locally (see scripts/demo-preflight.sh, or the
    local bring-up the caller does), with STAFF_ADMIN_PASSWORD provisioned.

Usage:
  STAFF_ADMIN_PASSWORD=... .venv/bin/python scripts/capture_demo_screenshots.py

Env overrides: BASE_URL, STAFF_ADMIN_USERNAME, TEST_BARCODE, TEST_PIN,
               CHROME_PATH, OUT_DIR, WIDTH.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8001").rstrip("/")
STAFF_USER = os.environ.get("STAFF_ADMIN_USERNAME", "admin")
STAFF_PW = os.environ.get("STAFF_ADMIN_PASSWORD")
BARCODE = os.environ.get("TEST_BARCODE", "12345678901234")
PIN = os.environ.get("TEST_PIN", "1234")
CHROME_PATH = os.environ.get(
    "CHROME_PATH",
    str(Path.home() / ".cache/ms-playwright/chromium-1208/chrome-linux64/chrome"),
)
OUT_DIR = Path(
    os.environ.get("OUT_DIR", "docs/presentation/2026-05-29/screenshots")
)
WIDTH = int(os.environ.get("WIDTH", "1366"))

SUBMIT = "form button[type=submit], form input[type=submit]"


def main() -> int:
    if not STAFF_PW:
        print("ERROR: STAFF_ADMIN_PASSWORD must be set", file=sys.stderr)
        return 2
    if not Path(CHROME_PATH).exists():
        print(f"ERROR: chromium not found at {CHROME_PATH}", file=sys.stderr)
        return 2

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results: list[tuple[str, bool, str]] = []

    def shot(page, name: str, full_page: bool) -> None:
        path = OUT_DIR / name
        page.screenshot(path=str(path), full_page=full_page)
        results.append((name, True, str(path)))
        print(f"  [ok] {name}")

    def shot_table(page, name: str) -> None:
        """Clip to the Datasette results table — drops the CREATE TABLE schema
        dump + export box that Datasette renders below it (slide clutter)."""
        path = OUT_DIR / name
        box = page.locator("table.rows-and-columns").first.bounding_box()
        height = int(box["y"] + box["height"] + 24) if box else 900
        page.screenshot(path=str(path), clip={"x": 0, "y": 0, "width": WIDTH, "height": height})
        results.append((name, True, str(path)))
        print(f"  [ok] {name}")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME_PATH,
            headless=True,
            args=["--no-sandbox"],
        )
        ctx = browser.new_context(
            viewport={"width": WIDTH, "height": 900}, device_scale_factor=2
        )
        page = ctx.new_page()
        page.set_default_timeout(15000)

        # --- 01: patron login page (unauthenticated) ---
        page.goto(f"{BASE_URL}/suggest-purchase", wait_until="networkidle")
        shot(page, "01-patron-login.png", full_page=False)

        # --- patron login -> submission form ---
        page.fill("input[name=barcode]", BARCODE)
        page.fill("input[name=pin]", PIN)
        page.click(SUBMIT)
        page.wait_for_load_state("networkidle")
        # Now authenticated; the same URL renders the submission form.
        page.wait_for_selector("textarea[name=query], input[name=query]")
        # --- 02: submission form, mid-fill (do NOT submit) ---
        page.fill(
            "textarea[name=query], input[name=query]",
            "The Anthropocene Reviewed by John Green - audiobook if possible",
        )
        shot(page, "02-patron-submit.png", full_page=False)

        # --- 03: my requests (seeded rows) ---
        page.goto(
            f"{BASE_URL}/suggest-purchase/my-requests", wait_until="networkidle"
        )
        shot(page, "03-patron-my-requests.png", full_page=True)

        # --- staff login -> table ---
        page.goto(
            f"{BASE_URL}/suggest-purchase/staff-login", wait_until="networkidle"
        )
        page.fill("input[name=username]", STAFF_USER)
        page.fill("input[name=password]", STAFF_PW)
        page.click(SUBMIT)
        page.wait_for_load_state("networkidle")

        # --- 04: staff table, filtered bot_status = completed, enrichment
        # columns selected so the table is narrow + readable (the raw 30-column
        # Datasette view pushes the enrichment columns off-screen). ---
        cols04 = "&".join(
            f"_col={c}"
            for c in (
                "raw_query",
                "format_preference",
                "bot_status",
                "catalog_match",
                "openlibrary_found",
            )
        )
        page.goto(
            f"{BASE_URL}/suggest_purchase/purchase_requests"
            f"?bot_status=completed&_sort=created_ts&{cols04}",
            wait_until="networkidle",
        )
        shot_table(page, "04-staff-table.png")

        # --- 05: the Yellowface request with its Open Library enrichment
        # surfaced (single-row filtered view incl. the enrichment payload). ---
        cols05 = "&".join(
            f"_col={c}"
            for c in (
                "raw_query",
                "catalog_match",
                "openlibrary_found",
                "openlibrary_enrichment_json",
            )
        )
        page.goto(
            f"{BASE_URL}/suggest_purchase/purchase_requests"
            f"?request_id__exact=demo:01-yellowface&{cols05}",
            wait_until="networkidle",
        )
        shot_table(page, "05-staff-detail.png")

        ctx.close()
        browser.close()

    print(f"\nCaptured {len(results)}/5 screenshots into {OUT_DIR}/")
    return 0 if len(results) == 5 else 1


if __name__ == "__main__":
    raise SystemExit(main())

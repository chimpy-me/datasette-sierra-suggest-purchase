"""Integration tests for the patron submission flow."""

import re
import sqlite3
from unittest.mock import AsyncMock, patch

import pytest


async def get_csrf_token_and_cookies(client, cookies):
    """Get CSRF token and cookies by loading the form page.

    Returns (token, combined_cookies) where combined_cookies includes both
    the original cookies and the ds_csrftoken cookie set by the response.
    """
    response = await client.get("/suggest-purchase", cookies=cookies)
    # Extract token from the hidden form field
    match = re.search(r'name="csrftoken" value="([^"]+)"', response.text)
    token = match.group(1) if match else None

    # Combine original cookies with any new cookies set by the response
    combined_cookies = dict(cookies) if cookies else {}
    if "ds_csrftoken" in response.cookies:
        combined_cookies["ds_csrftoken"] = response.cookies["ds_csrftoken"]

    return token, combined_cookies


class TestLoginPage:
    """Tests for the login page."""

    async def test_unauthenticated_shows_login_form(self, datasette):
        """Unauthenticated users see the login form."""
        response = await datasette.client.get("/suggest-purchase")
        assert response.status_code == 200
        assert "Library Card Number" in response.text
        assert "PIN" in response.text

    async def test_login_without_credentials_shows_error(self, datasette):
        """Login without credentials redirects with error."""
        response = await datasette.client.post(
            "/suggest-purchase/login",
            data={"barcode": "", "pin": ""},
            follow_redirects=False,
        )
        assert response.status_code == 302
        assert "error=" in response.headers.get("location", "")


class TestPatronLogin:
    """Tests for patron authentication."""

    async def test_successful_login_sets_cookie(self, datasette):
        """Successful Sierra auth sets the ds_actor cookie."""
        mock_patron_info = {
            "patron_record_id": 12345,
            "ptype": 3,
            "home_library": "MAIN",
            "name": "Test User",
        }

        with patch(
            "datasette_suggest_purchase.plugin.SierraClient.authenticate_patron",
            new_callable=AsyncMock,
            return_value=mock_patron_info,
        ):
            response = await datasette.client.post(
                "/suggest-purchase/login",
                data={"barcode": "12345678901234", "pin": "1234"},
                follow_redirects=False,
            )

        assert response.status_code == 302
        assert response.headers.get("location") == "/suggest-purchase"
        # Check cookie was set
        assert "ds_actor" in response.headers.get("set-cookie", "")

    async def test_login_enforces_https_when_configured(self, db_path):
        """Login rejects non-HTTPS when enforce_https is enabled."""
        from unittest.mock import AsyncMock, patch

        from datasette.app import Datasette

        ds = Datasette(
            [str(db_path)],
            config={
                "plugins": {
                    "datasette-suggest-purchase": {
                        "suggest_db_path": str(db_path),
                        "enforce_https": True,
                    }
                }
            },
        )

        with patch(
            "datasette_suggest_purchase.plugin.SierraClient.authenticate_patron",
            new_callable=AsyncMock,
            return_value={"patron_record_id": 12345},
        ):
            response = await ds.client.post(
                "/suggest-purchase/login",
                data={"barcode": "12345678901234", "pin": "1234"},
                follow_redirects=False,
            )

        assert response.status_code == 400
        assert "HTTPS required" in response.text

    async def test_failed_login_shows_error(self, datasette):
        """Failed Sierra auth redirects with error message."""
        with patch(
            "datasette_suggest_purchase.plugin.SierraClient.authenticate_patron",
            new_callable=AsyncMock,
            return_value=None,  # Auth failed
        ):
            response = await datasette.client.post(
                "/suggest-purchase/login",
                data={"barcode": "invalid", "pin": "wrong"},
                follow_redirects=False,
            )

        assert response.status_code == 302
        location = response.headers.get("location", "")
        assert "error=" in location
        assert "Invalid" in location or "invalid" in location.lower()

    async def test_sierra_connection_error_shows_friendly_message(self, datasette):
        """Sierra connection errors show a user-friendly message."""
        with patch(
            "datasette_suggest_purchase.plugin.SierraClient.authenticate_patron",
            new_callable=AsyncMock,
            side_effect=Exception("Connection refused"),
        ):
            response = await datasette.client.post(
                "/suggest-purchase/login",
                data={"barcode": "12345678901234", "pin": "1234"},
                follow_redirects=False,
            )

        assert response.status_code == 302
        location = response.headers.get("location", "")
        assert "Unable+to+connect" in location or "error=" in location


class TestSubmission:
    """Tests for purchase suggestion submission."""

    @pytest.fixture
    def actor_cookie(self, datasette):
        """Create a signed actor cookie for a patron."""
        actor = {
            "id": "patron:12345",
            "principal_type": "patron",
            "principal_id": "12345",
        }
        return datasette.sign({"a": actor}, "actor")

    async def test_authenticated_user_sees_submission_form(self, datasette, actor_cookie):
        """Authenticated patrons see the submission form."""
        response = await datasette.client.get(
            "/suggest-purchase",
            cookies={"ds_actor": actor_cookie},
        )
        assert response.status_code == 200
        assert "What would you like us to consider purchasing?" in response.text
        assert "Submit Suggestion" in response.text

    async def test_submit_creates_request(self, datasette, actor_cookie, db_path):
        """Submitting a suggestion creates a database record."""
        # Get CSRF token and cookies from the form page
        csrf_token, cookies = await get_csrf_token_and_cookies(
            datasette.client, {"ds_actor": actor_cookie}
        )
        assert csrf_token is not None, "Failed to get CSRF token from form"

        response = await datasette.client.post(
            "/suggest-purchase/submit",
            data={
                "query": "The Midnight Library by Matt Haig",
                "format": "ebook",
                "notes": "Heard great reviews",
                "csrftoken": csrf_token,
            },
            cookies=cookies,
            follow_redirects=False,
        )

        assert response.status_code == 302
        location = response.headers.get("location", "")
        assert "/suggest-purchase/confirmation" in location

        match = re.search(r"request_id=([^&]+)", location)
        assert match is not None
        request_id = match.group(1)

        # Verify database record
        conn = sqlite3.connect(db_path)
        cursor = conn.execute(
            "SELECT raw_query, format_preference, patron_notes, status FROM purchase_requests"
        )
        row = cursor.fetchone()
        cursor = conn.execute(
            """
            SELECT event_type, actor_id FROM request_events
            WHERE request_id = ?
            """,
            (request_id,),
        )
        events = cursor.fetchall()
        conn.close()

        assert row is not None
        assert row[0] == "The Midnight Library by Matt Haig"
        assert row[1] == "ebook"
        assert row[2] == "Heard great reviews"
        assert row[3] == "new"
        assert ("submitted", "patron:12345") in events

    async def test_submit_empty_query_shows_error(self, datasette, actor_cookie):
        """Submitting without a query shows an error."""
        # Get CSRF token and cookies from the form page
        csrf_token, cookies = await get_csrf_token_and_cookies(
            datasette.client, {"ds_actor": actor_cookie}
        )
        assert csrf_token is not None, "Failed to get CSRF token from form"

        response = await datasette.client.post(
            "/suggest-purchase/submit",
            data={"query": "", "format": "print", "csrftoken": csrf_token},
            cookies=cookies,
        )

        assert response.status_code == 200
        assert "Please enter" in response.text

    async def test_unauthenticated_submit_redirects_to_login(self, datasette):
        """Unauthenticated submission attempts redirect to login."""
        response = await datasette.client.post(
            "/suggest-purchase/submit",
            data={"query": "Some Book"},
            follow_redirects=False,
        )

        assert response.status_code == 302
        assert response.headers.get("location") == "/suggest-purchase"

    async def test_submit_page_has_dedup_panel(self, datasette, actor_cookie):
        """Submit page includes the catalog-dedup panel and lookup JS."""
        response = await datasette.client.get(
            "/suggest-purchase",
            cookies={"ds_actor": actor_cookie},
        )
        assert response.status_code == 200
        assert "catalog-lookup" in response.text       # the JS calls our route
        assert "already own" in response.text.lower()  # the panel copy


class TestMyRequests:
    """Tests for the My Requests page."""

    async def test_shows_only_own_requests(self, datasette, db_path):
        """Patrons only see their own requests."""
        # Insert requests for two different patrons
        conn = sqlite3.connect(db_path)
        insert_sql = """
            INSERT INTO purchase_requests
            (request_id, created_ts, patron_record_id, raw_query, status)
            VALUES (?, ?, ?, ?, ?)
        """
        conn.execute(insert_sql, ("req1", "2024-01-01T00:00:00Z", 12345, "My Book", "new"))
        conn.execute(
            insert_sql, ("req2", "2024-01-01T00:00:00Z", 99999, "Other Patron Book", "new")
        )
        conn.commit()
        conn.close()

        # Create authenticated cookie for patron 12345
        actor = {
            "id": "patron:12345",
            "principal_type": "patron",
            "principal_id": "12345",
        }
        cookie_value = datasette.sign({"a": actor}, "actor")

        response = await datasette.client.get(
            "/suggest-purchase/my-requests",
            cookies={"ds_actor": cookie_value},
        )

        assert response.status_code == 200
        assert "My Book" in response.text
        assert "Other Patron Book" not in response.text

    async def test_unauthenticated_redirects(self, datasette):
        """Unauthenticated users are redirected to login."""
        response = await datasette.client.get(
            "/suggest-purchase/my-requests",
            follow_redirects=False,
        )

        assert response.status_code == 302
        assert response.headers.get("location") == "/suggest-purchase"


class TestConfirmationAccess:
    """Tests for confirmation page access control."""

    async def test_confirmation_requires_ownership(self, datasette, db_path):
        """Patrons can only view their own confirmation."""
        conn = sqlite3.connect(db_path)
        conn.execute(
            """
            INSERT INTO purchase_requests
                (request_id, created_ts, patron_record_id, raw_query, status)
            VALUES
                ('req-own', '2024-01-01T00:00:00Z', 12345, 'Own Book', 'new'),
                ('req-other', '2024-01-01T00:00:00Z', 99999, 'Other Book', 'new')
            """
        )
        conn.commit()
        conn.close()

        actor = {
            "id": "patron:12345",
            "principal_type": "patron",
            "principal_id": "12345",
        }
        cookie_value = datasette.sign({"a": actor}, "actor")

        response = await datasette.client.get(
            "/suggest-purchase/confirmation?request_id=req-own",
            cookies={"ds_actor": cookie_value},
            follow_redirects=False,
        )
        assert response.status_code == 200
        assert "Own Book" in response.text

        response = await datasette.client.get(
            "/suggest-purchase/confirmation?request_id=req-other",
            cookies={"ds_actor": cookie_value},
            follow_redirects=False,
        )
        assert response.status_code == 302
        assert response.headers.get("location") == "/suggest-purchase"


class TestLogout:
    """Tests for logout functionality."""

    async def test_logout_clears_cookie(self, datasette):
        """Logout clears the session cookie."""
        response = await datasette.client.get(
            "/suggest-purchase/logout",
            follow_redirects=False,
        )

        assert response.status_code == 302
        set_cookie = response.headers.get("set-cookie", "")
        assert "ds_actor" in set_cookie
        cookie_cleared = (
            "Max-Age=0" in set_cookie or 'ds_actor=""' in set_cookie or "ds_actor=;" in set_cookie
        )
        assert cookie_cleared

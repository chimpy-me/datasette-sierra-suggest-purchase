"""
Datasette plugin for patron purchase suggestions with Sierra ILS integration.

POC Implementation - Minimal viable scope for 2-day demo:
- Patron login against Sierra
- Submit request (free-text)
- Confirmation page
- "My requests" page
- Staff update route (minimal)
"""

import json
import secrets
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx
from datasette import Response, hookimpl
from datasette.utils.asgi import Request
from itsdangerous import BadSignature

# -----------------------------------------------------------------------------
# Plugin Configuration
# -----------------------------------------------------------------------------


def get_plugin_config(datasette) -> dict[str, Any]:
    """Get plugin configuration from datasette.yaml."""
    config = datasette.plugin_config("datasette-suggest-purchase") or {}
    return {
        "sierra_api_base": config.get("sierra_api_base", "http://127.0.0.1:9009/iii/sierra-api"),
        "sierra_client_key": config.get("sierra_client_key", ""),
        "sierra_client_secret": config.get("sierra_client_secret", ""),
        "suggest_db_path": config.get("suggest_db_path", "suggest_purchase.db"),
        "rule_mode": config.get("rule_mode", "report"),
        "rules": config.get("rules", {}),
        "bot": config.get("bot", {}),
        "cookie_secure": config.get("cookie_secure", False),
        "enforce_https": config.get("enforce_https", False),
        # Hub-pull contribution feed settings (Task 1)
        "suggest_leaf_id": config.get("suggest_leaf_id", "leaf-unknown"),
        "suggest_feed_token": config.get("suggest_feed_token", None),
        "suggest_cadence_seconds": config.get("suggest_cadence_seconds", 300),
        # Catalog dedup mart (Task C1) — optional filesystem path to bundled SQLite
        "catalog_mart_path": config.get("catalog_mart_path", None),
    }


# -----------------------------------------------------------------------------
# Sierra API Client (minimal for POC)
# -----------------------------------------------------------------------------


class SierraClient:
    """Sierra API client for patron authentication and catalog search."""

    def __init__(self, base_url: str, client_key: str, client_secret: str):
        self.base_url = base_url.rstrip("/")
        self.client_key = client_key
        self.client_secret = client_secret
        self._token: str | None = None

    async def _get_token(self) -> str:
        """Get an OAuth2 access token."""
        if self._token:
            return self._token

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v6/token",
                auth=(self.client_key, self.client_secret),
                data={"grant_type": "client_credentials"},
            )
            response.raise_for_status()
            data = response.json()
            self._token = data["access_token"]
            assert self._token is not None
            return self._token

    async def authenticate_patron(self, barcode: str, pin: str) -> dict | None:
        """
        Authenticate a patron with barcode and PIN.

        Returns patron info dict on success, None on failure.
        """
        token = await self._get_token()

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v6/patrons/auth",
                headers={"Authorization": f"Bearer {token}"},
                json={"barcode": barcode, "pin": pin},
            )

            if response.status_code == 200:
                data = response.json()
                patron_id = data.get("patronId")
                if patron_id:
                    # Optionally fetch more patron details
                    patron_info = await self._get_patron_info(patron_id, token)
                    return patron_info
            return None

    async def _get_patron_info(self, patron_id: int, token: str) -> dict:
        """Fetch patron details by ID."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/v6/patrons/{patron_id}",
                headers={"Authorization": f"Bearer {token}"},
            )

            if response.status_code == 200:
                data = response.json()
                return {
                    "patron_record_id": data.get("id", patron_id),
                    "ptype": data.get("patronType"),
                    "home_library": data.get("homeLibraryCode"),
                    "name": data.get("names", ["Patron"])[0] if data.get("names") else "Patron",
                }

            # Fall back to minimal info
            return {"patron_record_id": patron_id}

    # -------------------------------------------------------------------------
    # Catalog Search Methods (M2: suggest-a-bot)
    # -------------------------------------------------------------------------

    async def search_by_isbn(self, isbn: str, limit: int = 10) -> dict:
        """
        Search catalog by ISBN.

        Args:
            isbn: ISBN to search (ISBN-10 or ISBN-13, with or without dashes)
            limit: Maximum results to return

        Returns:
            Sierra API response with 'total', 'start', 'entries' keys.
            Returns empty entries on error.
        """
        token = await self._get_token()
        # Normalize ISBN (remove dashes)
        clean_isbn = isbn.replace("-", "")

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    f"{self.base_url}/v6/bibs",
                    headers={"Authorization": f"Bearer {token}"},
                    params={"isbn": clean_isbn, "limit": limit},
                    timeout=30.0,
                )
                if response.status_code == 200:
                    return response.json()
            except httpx.RequestError as e:
                print(f"[SierraClient] ISBN search error: {e}")

        return {"total": 0, "start": 0, "entries": []}

    async def search_by_title_author(
        self,
        title: str | None = None,
        author: str | None = None,
        limit: int = 10,
    ) -> dict:
        """
        Search catalog by title and/or author keywords.

        Args:
            title: Title keyword search
            author: Author keyword search
            limit: Maximum results to return

        Returns:
            Sierra API response with 'total', 'start', 'entries' keys.
            Returns empty entries on error.
        """
        if not title and not author:
            return {"total": 0, "start": 0, "entries": []}

        token = await self._get_token()
        params: dict[str, Any] = {"limit": limit}
        if title:
            params["title"] = title
        if author:
            params["author"] = author

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    f"{self.base_url}/v6/bibs",
                    headers={"Authorization": f"Bearer {token}"},
                    params=params,
                    timeout=30.0,
                )
                if response.status_code == 200:
                    return response.json()
            except httpx.RequestError as e:
                print(f"[SierraClient] Title/author search error: {e}")

        return {"total": 0, "start": 0, "entries": []}

    async def get_item_availability(self, bib_ids: list[str], limit: int = 50) -> dict:
        """
        Get item availability for one or more bib records.

        Args:
            bib_ids: List of bib IDs to check
            limit: Maximum items to return

        Returns:
            Sierra API response with 'total', 'start', 'entries' keys.
            Each entry contains item status, location, call number, etc.
        """
        if not bib_ids:
            return {"total": 0, "start": 0, "entries": []}

        token = await self._get_token()
        bib_ids_param = ",".join(bib_ids)

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    f"{self.base_url}/v6/items",
                    headers={"Authorization": f"Bearer {token}"},
                    params={"bibIds": bib_ids_param, "limit": limit},
                    timeout=30.0,
                )
                if response.status_code == 200:
                    return response.json()
            except httpx.RequestError as e:
                print(f"[SierraClient] Item availability error: {e}")

        return {"total": 0, "start": 0, "entries": []}


# -----------------------------------------------------------------------------
# Database Helpers
# -----------------------------------------------------------------------------


def get_db_path(datasette) -> Path:
    """Get the path to the suggest_purchase database."""
    config = get_plugin_config(datasette)
    return Path(config["suggest_db_path"])


def get_catalog_mart_path(datasette) -> str | None:
    """Filesystem path to the bundled catalog holdings SQLite, or None if unset."""
    return get_plugin_config(datasette).get("catalog_mart_path")


def ensure_db_exists(db_path: Path) -> None:
    """Ensure the database exists with the correct schema.

    Uses the migration system to create/update the database.
    This is idempotent - safe to call multiple times.
    """
    from datasette_suggest_purchase.migrations import run_migrations

    run_migrations(db_path, verbose=False)


def get_login_rate_limit_config(config: dict[str, Any]) -> tuple[int, int]:
    """Return (max_attempts, window_seconds) for login rate limiting."""
    rules = config.get("rules", {}) if config else {}
    login_rules = rules.get("login_rate_limit") or rules.get("rate_limit") or {}

    max_attempts = int(login_rules.get("max_attempts") or login_rules.get("max") or 5)

    window_seconds = login_rules.get("window_seconds")
    if window_seconds is None:
        window_days = login_rules.get("window_days")
        window_seconds = int(float(window_days) * 86400) if window_days is not None else 900
    else:
        window_seconds = int(window_seconds)

    return max_attempts, window_seconds


def openlibrary_enabled(config: dict[str, Any]) -> bool:
    """Return whether Open Library enrichment is enabled in plugin config."""
    bot_config = config.get("bot") or {}
    openlibrary = bot_config.get("openlibrary") or {}
    return bool(openlibrary.get("enabled", True))


def openlibrary_allow_pii(config: dict[str, Any]) -> bool:
    """Return whether Open Library calls may include PII in queries."""
    bot_config = config.get("bot") or {}
    openlibrary = bot_config.get("openlibrary") or {}
    return bool(openlibrary.get("allow_pii", False))


def cookie_secure(request: Request, config: dict[str, Any]) -> bool:
    """Return True if cookies should be marked Secure."""
    if request.scheme == "https":
        return True
    return bool(config.get("cookie_secure", False))


def enforce_https(config: dict[str, Any]) -> bool:
    """Return True if HTTPS should be enforced for auth cookies."""
    return bool(config.get("enforce_https", False))


def get_client_ip(request: Request) -> str | None:
    """Best-effort client IP extraction."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    client = request.scope.get("client")
    if client:
        return client[0]
    return None


def is_rate_limited(
    db_path: Path,
    principal_type: str,
    principal_id: str,
    ip: str | None,
    max_attempts: int,
    window_seconds: int,
) -> bool:
    """Return True if rate limit exceeded for principal or IP."""
    if max_attempts <= 0:
        return False

    cutoff = datetime.now(UTC).timestamp() - window_seconds
    cutoff_iso = datetime.fromtimestamp(cutoff, UTC).isoformat()

    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.execute(
            """
            SELECT COUNT(*) FROM login_attempts
            WHERE principal_type = ? AND principal_id = ? AND success = 0 AND ts >= ?
            """,
            (principal_type, principal_id, cutoff_iso),
        )
        principal_failures = cursor.fetchone()[0]

        ip_failures = 0
        if ip:
            cursor = conn.execute(
                """
                SELECT COUNT(*) FROM login_attempts
                WHERE ip = ? AND success = 0 AND ts >= ?
                """,
                (ip, cutoff_iso),
            )
            ip_failures = cursor.fetchone()[0]
    finally:
        conn.close()

    return principal_failures >= max_attempts or ip_failures >= max_attempts


def record_login_attempt(
    db_path: Path,
    principal_type: str,
    principal_id: str,
    ip: str | None,
    success: bool,
) -> None:
    """Record a login attempt for rate limiting."""
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO login_attempts
                (attempt_id, ts, principal_type, principal_id, ip, success)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                secrets.token_hex(16),
                datetime.now(UTC).isoformat(),
                principal_type,
                principal_id,
                ip,
                1 if success else 0,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def record_request_event(
    db_path: Path,
    request_id: str,
    actor_id: str,
    event_type: str,
    payload: dict[str, Any] | None = None,
) -> None:
    """Record a request event for audit trail."""
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO request_events
                (event_id, request_id, ts, actor_id, event_type, payload_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                secrets.token_hex(16),
                request_id,
                datetime.now(UTC).isoformat(),
                actor_id,
                event_type,
                json.dumps(payload) if payload else None,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def sanitize_csv_cell(value: Any) -> Any:
    """Prevent CSV injection by prefixing dangerous values."""
    if isinstance(value, str):
        stripped = value.lstrip()
        if stripped and stripped[0] in ("=", "+", "-", "@"):
            return "'" + value
    return value


def sanitize_csv_data(data: dict[str, Any]) -> dict[str, Any]:
    """Sanitize CSV rows for purchase_requests exports."""
    if data.get("table") != "purchase_requests":
        return data

    columns = data.get("columns") or []
    column_names = []
    for col in columns:
        if isinstance(col, dict):
            column_names.append(col.get("name"))
        else:
            column_names.append(col)

    target_columns = {"raw_query", "patron_notes", "staff_notes"}
    idxs = [i for i, name in enumerate(column_names) if name in target_columns]
    if not idxs:
        return data

    rows = data.get("rows") or []
    sanitized_rows = []
    for row in rows:
        row_list = list(row)
        for i in idxs:
            if i < len(row_list):
                row_list[i] = sanitize_csv_cell(row_list[i])
        sanitized_rows.append(tuple(row_list))
    data["rows"] = sanitized_rows
    return data


def install_csv_sanitizer() -> None:
    """Patch Datasette CSV streaming to sanitize purchase_requests exports."""
    from datasette.views import base as base_view
    from datasette.views import database as database_view
    from datasette.views import table as table_view

    if getattr(base_view, "_safe_csv_installed", False):
        return

    original_stream_csv = base_view.stream_csv

    async def safe_stream_csv(datasette, fetch_data, request, database):
        async def safe_fetch_data(request, **kwargs):
            data, _, _ = await fetch_data(request, **kwargs)
            data = sanitize_csv_data(data)
            return data, None, None

        return await original_stream_csv(datasette, safe_fetch_data, request, database)

    base_view.stream_csv = safe_stream_csv
    table_view.stream_csv = safe_stream_csv
    database_view.stream_csv = safe_stream_csv
    base_view._safe_csv_installed = True  # type: ignore[attr-defined]


async def rate_limited_response(datasette, request, template_name: str) -> Response:
    """Render a rate limit error with status 429."""
    return Response.html(
        await datasette.render_template(
            template_name,
            {"error": "Too many login attempts. Please wait and try again.", "request": request},
            request=request,
        ),
        status=429,
    )


# -----------------------------------------------------------------------------
# Actor Helpers
# -----------------------------------------------------------------------------


def get_patron_actor(request: Request) -> dict | None:
    """Get the patron actor from the request, if authenticated."""
    actor = request.actor
    if actor and actor.get("principal_type") == "patron":
        return actor
    return None


def is_staff(request: Request) -> bool:
    """Check if the current user is staff."""
    actor = request.actor
    return actor is not None and actor.get("principal_type") == "staff"


def get_patron_record_id(patron: dict[str, Any]) -> int | None:
    """Extract patron_record_id from the actor."""
    principal_id = patron.get("principal_id")
    if principal_id is not None:
        try:
            return int(principal_id)
        except (TypeError, ValueError):
            return None
    sierra = patron.get("sierra") or {}
    record_id = sierra.get("patron_record_id")
    if record_id is None:
        return None
    try:
        return int(record_id)
    except (TypeError, ValueError):
        return None


# -----------------------------------------------------------------------------
# Template Rendering Helper
# -----------------------------------------------------------------------------


async def render_template(datasette, request, template_name: str, context: dict) -> Response:
    """Render a template with the given context."""
    return Response.html(
        await datasette.render_template(
            template_name,
            {**context, "request": request},
            request=request,
        )
    )


def validate_csrf(request: Request, datasette, formdata: dict[str, Any]) -> bool:
    """Validate CSRF token for a POSTed form using Datasette's signing secret."""
    csrf_form = formdata.get("csrftoken", "")
    csrf_cookie = request.cookies.get("ds_csrftoken", "")
    if not csrf_form or not csrf_cookie:
        return False
    try:
        datasette.unsign(csrf_cookie, "csrftoken")
        datasette.unsign(csrf_form, "csrftoken")
    except BadSignature:
        return False
    return secrets.compare_digest(csrf_cookie, csrf_form)


# -----------------------------------------------------------------------------
# Routes
# -----------------------------------------------------------------------------


async def suggest_purchase_index(request: Request, datasette) -> Response:
    """
    Main suggest-purchase page.

    If not authenticated: show login form.
    If authenticated: show submission form.
    """
    patron = get_patron_actor(request)

    if patron:
        # Show submission form
        return await render_template(
            datasette,
            request,
            "suggest_purchase_form.html",
            {"patron": patron},
        )
    else:
        # Show login form
        error = request.args.get("error", "")
        return await render_template(
            datasette,
            request,
            "suggest_purchase_login.html",
            {"error": error},
        )


async def suggest_purchase_login(request: Request, datasette) -> Response:
    """Handle patron login POST."""
    if request.method != "POST":
        return Response.redirect("/suggest-purchase")

    config = get_plugin_config(datasette)
    if enforce_https(config) and request.scheme != "https":
        return Response.text("HTTPS required", status=400)

    # Get form data
    formdata = await request.post_vars()
    barcode = formdata.get("barcode", "").strip()
    pin = formdata.get("pin", "").strip()

    if not barcode or not pin:
        error_msg = "Please enter your library card number and PIN."
        return Response.redirect("/suggest-purchase?" + urlencode({"error": error_msg}))

    db_path = get_db_path(datasette)
    ensure_db_exists(db_path)

    max_attempts, window_seconds = get_login_rate_limit_config(config)
    client_ip = get_client_ip(request)
    if is_rate_limited(
        db_path=db_path,
        principal_type="patron",
        principal_id=barcode,
        ip=client_ip,
        max_attempts=max_attempts,
        window_seconds=window_seconds,
    ):
        return await rate_limited_response(datasette, request, "suggest_purchase_login.html")

    # Authenticate with Sierra
    client = SierraClient(
        config["sierra_api_base"],
        config["sierra_client_key"],
        config["sierra_client_secret"],
    )

    try:
        patron_info = await client.authenticate_patron(barcode, pin)
    except Exception as e:
        # Log the error but show a generic message
        print(f"[suggest-purchase] Sierra auth error: {e}")
        error_msg = "Unable to connect to library system. Please try again."
        return Response.redirect("/suggest-purchase?" + urlencode({"error": error_msg}))

    if patron_info is None:
        record_login_attempt(db_path, "patron", barcode, client_ip, success=False)
        error_msg = "Invalid library card number or PIN."
        return Response.redirect("/suggest-purchase?" + urlencode({"error": error_msg}))

    record_login_attempt(db_path, "patron", barcode, client_ip, success=True)

    # Build patron actor
    patron_record_id = patron_info["patron_record_id"]
    actor = {
        "id": f"patron:{patron_record_id}",
        "principal_type": "patron",
        "principal_id": str(patron_record_id),
    }

    # Set the actor cookie and redirect
    response = Response.redirect("/suggest-purchase")
    response.set_cookie(
        "ds_actor",
        datasette.sign({"a": actor}, "actor"),
        httponly=True,
        samesite="lax",
        secure=cookie_secure(request, config),
        max_age=3600 * 24,  # 24 hours
    )

    return response


async def suggest_purchase_logout(request: Request, datasette) -> Response:
    """Handle patron logout."""
    response = Response.redirect("/suggest-purchase")
    response.set_cookie("ds_actor", "", max_age=0)
    return response


async def suggest_purchase_submit(request: Request, datasette) -> Response:
    """Handle purchase suggestion submission."""
    if request.method != "POST":
        return Response.redirect("/suggest-purchase")

    patron = get_patron_actor(request)
    if not patron:
        return Response.redirect("/suggest-purchase")

    # Get form data
    formdata = await request.post_vars()
    raw_query = formdata.get("query", "").strip()
    format_preference = formdata.get("format", "").strip() or None
    patron_notes = formdata.get("notes", "").strip() or None

    if not raw_query:
        error_msg = "Please enter what you would like us to consider purchasing."
        return await render_template(
            datasette,
            request,
            "suggest_purchase_form.html",
            {"patron": patron, "error": error_msg},
        )

    # Create the request record
    request_id = secrets.token_hex(16)
    created_ts = datetime.now(UTC).isoformat()
    patron_record_id = get_patron_record_id(patron)
    if patron_record_id is None:
        return Response.redirect("/suggest-purchase")

    db_path = get_db_path(datasette)
    ensure_db_exists(db_path)

    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO purchase_requests
                (request_id, created_ts, patron_record_id, raw_query,
                 format_preference, patron_notes, status)
            VALUES (?, ?, ?, ?, ?, ?, 'new')
            """,
            (request_id, created_ts, patron_record_id, raw_query, format_preference, patron_notes),
        )
        conn.commit()
    finally:
        conn.close()

    record_request_event(
        db_path,
        request_id,
        actor_id=f"patron:{patron_record_id}",
        event_type="submitted",
    )

    return Response.redirect(f"/suggest-purchase/confirmation?request_id={request_id}")


async def suggest_purchase_confirmation(request: Request, datasette) -> Response:
    """Show submission confirmation."""
    patron = get_patron_actor(request)
    if not patron:
        return Response.redirect("/suggest-purchase")

    request_id = request.args.get("request_id", "")
    patron_record_id = get_patron_record_id(patron)
    if patron_record_id is None:
        return Response.redirect("/suggest-purchase")

    db_path = get_db_path(datasette)
    if not db_path.exists():
        return Response.redirect("/suggest-purchase")

    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.execute(
            """
            SELECT raw_query, format_preference, created_ts
            FROM purchase_requests WHERE request_id = ? AND patron_record_id = ?
            """,
            (request_id, patron_record_id),
        )
        row = cursor.fetchone()
    finally:
        conn.close()

    if not row:
        return Response.redirect("/suggest-purchase")

    return await render_template(
        datasette,
        request,
        "suggest_purchase_confirmation.html",
        {
            "patron": patron,
            "request_id": request_id,
            "raw_query": row[0],
            "format_preference": row[1],
            "created_ts": row[2],
        },
    )


async def suggest_purchase_my_requests(request: Request, datasette) -> Response:
    """Show patron's own requests."""
    patron = get_patron_actor(request)
    if not patron:
        return Response.redirect("/suggest-purchase")

    patron_record_id = get_patron_record_id(patron)
    if patron_record_id is None:
        return Response.redirect("/suggest-purchase")

    db_path = get_db_path(datasette)
    if not db_path.exists():
        requests_list = []
    else:
        conn = sqlite3.connect(db_path)
        try:
            cursor = conn.execute(
                """
                SELECT request_id, raw_query, format_preference, status, created_ts
                FROM purchase_requests
                WHERE patron_record_id = ?
                ORDER BY created_ts DESC
                """,
                (patron_record_id,),
            )
            requests_list = [
                {
                    "request_id": row[0],
                    "raw_query": row[1],
                    "format_preference": row[2],
                    "status": row[3],
                    "created_ts": row[4],
                }
                for row in cursor.fetchall()
            ]
        finally:
            conn.close()

    return await render_template(
        datasette,
        request,
        "suggest_purchase_my_requests.html",
        {"patron": patron, "requests": requests_list},
    )


async def staff_login_page(request: Request, datasette) -> Response:
    """Show staff login form or handle login POST."""
    if request.method == "POST":
        return await staff_login_submit(request, datasette)

    # GET - show login form
    error = request.args.get("error", "")
    return await render_template(
        datasette,
        request,
        "suggest_purchase_staff_login.html",
        {"error": error},
    )


async def staff_logout(request: Request, datasette) -> Response:
    """Handle staff logout."""
    response = Response.redirect("/suggest-purchase/staff-login")
    response.set_cookie("ds_actor", "", max_age=0)
    return response


async def staff_login_submit(request: Request, datasette) -> Response:
    """Handle staff login POST."""
    from datasette_suggest_purchase.staff_auth import authenticate_staff

    config = get_plugin_config(datasette)
    if enforce_https(config) and request.scheme != "https":
        return Response.text("HTTPS required", status=400)

    formdata = await request.post_vars()
    username = formdata.get("username", "").strip()
    password = formdata.get("password", "").strip()

    if not validate_csrf(request, datasette, formdata):
        return Response.text("Invalid CSRF token", status=403)

    if not username or not password:
        error_msg = "Please enter your username and password."
        return Response.redirect("/suggest-purchase/staff-login?" + urlencode({"error": error_msg}))

    db_path = get_db_path(datasette)
    ensure_db_exists(db_path)

    max_attempts, window_seconds = get_login_rate_limit_config(config)
    client_ip = get_client_ip(request)
    if is_rate_limited(
        db_path=db_path,
        principal_type="staff",
        principal_id=username,
        ip=client_ip,
        max_attempts=max_attempts,
        window_seconds=window_seconds,
    ):
        return await rate_limited_response(datasette, request, "suggest_purchase_staff_login.html")

    account = authenticate_staff(db_path, username, password)

    if account is None:
        record_login_attempt(db_path, "staff", username, client_ip, success=False)
        error_msg = "Invalid username or password."
        return Response.redirect("/suggest-purchase/staff-login?" + urlencode({"error": error_msg}))

    record_login_attempt(db_path, "staff", username, client_ip, success=True)

    # Build staff actor
    actor = {
        "id": f"staff:{username}",
        "principal_type": "staff",
        "principal_id": username,
        "display": account.get("display_name") or username,
    }

    # Set the actor cookie and redirect to staff view
    response = Response.redirect("/suggest_purchase/purchase_requests")
    response.set_cookie(
        "ds_actor",
        datasette.sign({"a": actor}, "actor"),
        httponly=True,
        samesite="lax",
        secure=cookie_secure(request, config),
        max_age=3600 * 8,  # 8 hours for staff sessions
    )

    return response


async def staff_test_openlibrary(request: Request, datasette) -> Response:
    """Staff route to test Open Library enrichment."""
    if not is_staff(request):
        return Response.redirect("/suggest-purchase/staff-login")

    config = get_plugin_config(datasette)
    if not openlibrary_enabled(config):
        return await render_template(
            datasette,
            request,
            "suggest_purchase_test_openlibrary.html",
            {"error": "Open Library enrichment is disabled."},
        )

    context: dict[str, Any] = {
        "isbn": "",
        "title": "",
        "author": "",
        "request_id": "",
        "result": None,
        "error": None,
    }

    if request.method == "POST":
        formdata = await request.post_vars()
        isbn = formdata.get("isbn", "").strip()
        title = formdata.get("title", "").strip()
        author = formdata.get("author", "").strip()
        request_id = formdata.get("request_id", "").strip()

        context["isbn"] = isbn
        context["title"] = title
        context["author"] = author
        context["request_id"] = request_id

        # Import Open Library client
        from suggest_a_bot.openlibrary import OpenLibraryClient, enrich_from_openlibrary, scrub_pii

        # If request_id provided, load evidence from that request
        if request_id and not isbn and not title:
            db_path = get_db_path(datasette)
            if db_path.exists():
                conn = sqlite3.connect(db_path)
                try:
                    cursor = conn.execute(
                        """SELECT raw_query, evidence_packet_json, catalog_match,
                                  openlibrary_enrichment_json
                           FROM purchase_requests WHERE request_id = ?""",
                        (request_id,),
                    )
                    row = cursor.fetchone()
                    if row:
                        context["raw_query"] = row[0]
                        context["catalog_match"] = row[2]
                        context["existing_enrichment"] = row[3]

                        # Parse evidence packet to get ISBN/title/author
                        if row[1]:
                            evidence = json.loads(row[1])
                            identifiers = evidence.get("identifiers", {})
                            extracted = evidence.get("extracted", {})
                            if identifiers.get("isbn"):
                                isbn = identifiers["isbn"][0]
                                context["isbn"] = isbn
                            if extracted.get("title_guess"):
                                title = extracted["title_guess"]
                                context["title"] = title
                            if extracted.get("author_guess"):
                                author = extracted["author_guess"]
                                context["author"] = author
                    else:
                        context["error"] = f"Request {request_id} not found"
                finally:
                    conn.close()

        if not openlibrary_allow_pii(config):
            isbn = scrub_pii(isbn)
            title = scrub_pii(title)
            author = scrub_pii(author)

        # Run enrichment if we have criteria
        if isbn or title:
            try:
                client = OpenLibraryClient(timeout_seconds=15.0, max_search_results=5)
                enrichment = await enrich_from_openlibrary(
                    client=client,
                    isbn=isbn if isbn else None,
                    title=title if title else None,
                    author=author if author else None,
                )
                context["result"] = enrichment.to_dict()
            except Exception as e:
                context["error"] = f"Open Library error: {e}"
        elif not request_id:
            context["error"] = "Please enter an ISBN, title, or request ID"

    # Also get recent requests for quick selection
    db_path = get_db_path(datasette)
    recent_requests = []
    if db_path.exists():
        conn = sqlite3.connect(db_path)
        try:
            cursor = conn.execute(
                """SELECT request_id, raw_query, catalog_match, openlibrary_found
                   FROM purchase_requests
                   ORDER BY created_ts DESC LIMIT 10"""
            )
            recent_requests = [
                {
                    "request_id": row[0],
                    "raw_query": row[1][:50] + "..." if len(row[1]) > 50 else row[1],
                    "catalog_match": row[2],
                    "openlibrary_found": row[3],
                }
                for row in cursor.fetchall()
            ]
        finally:
            conn.close()

    context["recent_requests"] = recent_requests

    return await render_template(
        datasette,
        request,
        "suggest_purchase_test_openlibrary.html",
        context,
    )


async def staff_request_update(request: Request, datasette) -> Response:
    """Staff route to update a request's status and notes."""
    # Check staff authorization - POC uses simple principal_type check
    if not is_staff(request):
        return Response.text("Unauthorized", status=403)

    if request.method != "POST":
        return Response.text("Method not allowed", status=405)

    # Extract request_id from URL path
    path_parts = request.url_vars.get("request_id")
    if not path_parts:
        return Response.text("Missing request_id", status=400)

    request_id = path_parts

    formdata = await request.post_vars()
    new_status = formdata.get("status", "").strip()
    staff_notes = formdata.get("staff_notes", "").strip() or None

    valid_statuses = ["new", "in_review", "ordered", "declined", "duplicate_or_already_owned"]
    if new_status and new_status not in valid_statuses:
        return Response.text(f"Invalid status. Must be one of: {valid_statuses}", status=400)

    db_path = get_db_path(datasette)
    if not db_path.exists():
        return Response.text("Database not found", status=404)

    updated_ts = datetime.now(UTC).isoformat()

    conn = sqlite3.connect(db_path)
    try:
        if new_status and staff_notes is not None:
            conn.execute(
                """UPDATE purchase_requests
                SET status = ?, staff_notes = ?, updated_ts = ? WHERE request_id = ?""",
                (new_status, staff_notes, updated_ts, request_id),
            )
        elif new_status:
            conn.execute(
                "UPDATE purchase_requests SET status = ?, updated_ts = ? WHERE request_id = ?",
                (new_status, updated_ts, request_id),
            )
        elif staff_notes is not None:
            conn.execute(
                "UPDATE purchase_requests SET staff_notes = ?, updated_ts = ? WHERE request_id = ?",
                (staff_notes, updated_ts, request_id),
            )
        conn.commit()
    finally:
        conn.close()

    if new_status:
        record_request_event(
            db_path,
            request_id,
            actor_id=f"staff:{request.actor.get('principal_id')}",
            event_type="status_changed",
            payload={"status": new_status},
        )
    if staff_notes is not None:
        record_request_event(
            db_path,
            request_id,
            actor_id=f"staff:{request.actor.get('principal_id')}",
            event_type="note_added",
            payload={"note_added": True},
        )

    # Redirect back to the Datasette table view
    return Response.redirect(f"/suggest_purchase/purchase_requests/{request_id}")


# -----------------------------------------------------------------------------
# Datasette Hooks
# -----------------------------------------------------------------------------


@hookimpl
def register_routes():
    """Register plugin routes with Datasette."""
    from datasette_suggest_purchase.catalog_lookup import catalog_lookup
    from datasette_suggest_purchase.feed import suggestions_feed, well_known_suggestions

    return [
        # Patron routes
        (r"^/suggest-purchase$", suggest_purchase_index),
        (r"^/suggest-purchase/login$", suggest_purchase_login),
        (r"^/suggest-purchase/logout$", suggest_purchase_logout),
        (r"^/suggest-purchase/submit$", suggest_purchase_submit),
        (r"^/suggest-purchase/confirmation$", suggest_purchase_confirmation),
        (r"^/suggest-purchase/my-requests$", suggest_purchase_my_requests),
        # Staff routes
        (r"^/suggest-purchase/staff-login$", staff_login_page),
        (r"^/suggest-purchase/staff-logout$", staff_logout),
        (r"^/suggest-purchase/staff/test-openlibrary$", staff_test_openlibrary),
        (r"^/-/suggest-purchase/request/(?P<request_id>[^/]+)/update$", staff_request_update),
        # Catalog dedup lookup (Task C1)
        (r"^/-/suggest-purchase/catalog-lookup$", catalog_lookup),
        # Hub-pull contribution feed routes
        (r"^/\.well-known/suggestions$", well_known_suggestions),
        (r"^/\.well-known/suggestions/feed$", suggestions_feed),
    ]


@hookimpl
def extra_template_vars(datasette):
    """Provide extra template variables."""
    return {
        "suggest_purchase_version": "0.1.0",
    }


# Register templates directory
TEMPLATES_DIR = Path(__file__).parent / "templates"


@hookimpl
def prepare_jinja2_environment(env, datasette):
    """Add the plugin's templates directory to the Jinja2 environment."""
    from jinja2 import ChoiceLoader, FileSystemLoader

    # Prepend our templates to the loader
    if hasattr(env, "loader"):
        env.loader = ChoiceLoader([FileSystemLoader(str(TEMPLATES_DIR)), env.loader])


@hookimpl
def skip_csrf(datasette, scope):
    """
    Skip CSRF for specific routes with deliberate reasons.

    - Login routes: No prior authenticated page to obtain a token
    """
    path = scope.get("path", "")
    # Patron login: no prior authenticated page to get token
    if path == "/suggest-purchase/login":
        return True
    return None


@hookimpl
def startup(datasette):
    """
    Run on Datasette startup.

    Syncs staff admin account from environment variables if configured.
    """
    from datasette_suggest_purchase.staff_auth import sync_admin_from_env

    db_path = get_db_path(datasette)
    ensure_db_exists(db_path)
    sync_admin_from_env(db_path, verbose=True)
    install_csv_sanitizer()


@hookimpl
def permission_allowed(datasette, actor, action):
    """
    Handle permission checks for custom plugin actions.

    Note: Built-in Datasette actions (view-table, view-database, execute-sql)
    are now handled by YAML config in datasette.yaml under 'databases'.
    """
    if not actor:
        return None

    principal_type = actor.get("principal_type")

    # Patron permissions
    if action == "suggest_purchase_submit":
        return principal_type == "patron"

    if action == "suggest_purchase_view_own":
        return principal_type == "patron"

    # Staff permissions
    if action in ("suggest_purchase_review", "suggest_purchase_update", "suggest_purchase_export"):
        return principal_type == "staff"

    return None

"""
Connects to a Turso (libSQL) hosted database - used ONLY for bias_history,
the one piece of data on this dashboard that needs to survive Render
redeploys.

Uses the `libsql_client` package (HTTP-based), NOT the `libsql` package -
the latter bundles a native compiled SQLite-compatible engine, which
crashed the entire server process (exit status 139 / segfault) on
Render. libsql_client talks to Turso purely over the network instead,
avoiding that native component entirely - much safer for this use case,
since we only need simple inserts/selects, not local embedded storage.

Setup:
1. Sign up free at https://turso.tech
2. Create a database (via their web dashboard or CLI)
3. Get your database URL and an auth token from the dashboard
4. Set two environment variables on Render:
   - TURSO_DATABASE_URL (starts with libsql://)
   - TURSO_AUTH_TOKEN
"""
import os
import libsql_client

TURSO_DATABASE_URL = os.environ.get("TURSO_DATABASE_URL", "")
TURSO_AUTH_TOKEN = os.environ.get("TURSO_AUTH_TOKEN", "")


def _http_url():
    """
    libsql_client's simple HTTP mode (no transactions needed for our
    basic inserts/selects) wants an http(s):// URL, not libsql:// - this
    converts automatically so you don't have to edit the URL by hand.
    """
    return TURSO_DATABASE_URL.replace("libsql://", "https://", 1)


def get_turso_client():
    """
    Returns a new Turso client (use as a context manager: `with
    get_turso_client() as client:`). Raises RuntimeError if the
    environment variables aren't set - callers should catch this and
    degrade gracefully rather than crash the whole page.
    """
    if not TURSO_DATABASE_URL or not TURSO_AUTH_TOKEN:
        raise RuntimeError("Set TURSO_DATABASE_URL and TURSO_AUTH_TOKEN environment variables first.")
    return libsql_client.create_client_sync(_http_url(), auth_token=TURSO_AUTH_TOKEN)


def init_turso_db():
    """Creates the bias_history table if it doesn't already exist. Safe to call every time the app starts."""
    with get_turso_client() as client:
        client.execute(
            """
            CREATE TABLE IF NOT EXISTS bias_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                storage_period TEXT NOT NULL UNIQUE,
                bias TEXT NOT NULL,
                score REAL NOT NULL,
                recorded_at TEXT NOT NULL
            )
            """
        )


if __name__ == "__main__":
    init_turso_db()
    print("Turso bias_history table ready.")

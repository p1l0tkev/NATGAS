"""
Connects to a Turso (libSQL) hosted database - used ONLY for bias_history,
the one piece of data on this dashboard that actually needs to survive
across deploys. Everything else (the fundamentals cache, price cache,
live price cache) lives in the regular local SQLite file and is fine to
lose on redeploy, since it just re-fetches from EIA/NOAA/OilPriceAPI on
the next page view anyway.

Render's free web service tier wipes its local filesystem on every
redeploy - so a table meant to build a long-term track record can't live
there.

Setup:
1. Sign up free at https://turso.tech
2. Create a database (via their web dashboard or CLI)
3. Get your database URL and an auth token from the dashboard
4. Set two environment variables on Render:
   - TURSO_DATABASE_URL (starts with libsql://)
   - TURSO_AUTH_TOKEN

Requires the `libsql` package (see requirements.txt).
"""
import os
import libsql

TURSO_DATABASE_URL = os.environ.get("TURSO_DATABASE_URL", "")
TURSO_AUTH_TOKEN = os.environ.get("TURSO_AUTH_TOKEN", "")


def get_turso_connection():
    """
    Returns a new connection to the Turso database. Raises RuntimeError if
    the environment variables aren't set - callers should catch this and
    degrade gracefully (e.g. skip history tracking) rather than crash the
    whole page, since this is a nice-to-have on top of the core dashboard.
    """
    if not TURSO_DATABASE_URL or not TURSO_AUTH_TOKEN:
        raise RuntimeError("Set TURSO_DATABASE_URL and TURSO_AUTH_TOKEN environment variables first.")
    return libsql.connect(database=TURSO_DATABASE_URL, auth_token=TURSO_AUTH_TOKEN)


def init_turso_db():
    """Creates the bias_history table if it doesn't already exist. Safe to call every time the app starts."""
    conn = get_turso_connection()
    conn.execute(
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
    conn.commit()


if __name__ == "__main__":
    init_turso_db()
    print("Turso bias_history table ready.")

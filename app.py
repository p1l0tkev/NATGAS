import os
import sqlite3
import json
from datetime import datetime, timezone
from flask import Flask, request, render_template, g
from natgas.scoring import get_fundamental_bias
from natgas.price_client import fetch_price_history
from natgas.live_price_client import fetch_live_price
from natgas.history import record_bias_if_new, get_comparison_table
from natgas.turso_db import init_turso_db

app = Flask(__name__)

# How long cached results stay valid before re-fetching. Storage reports
# only update weekly and weather roughly daily, so there's no need to hit
# those APIs on every page view. The historical price chart updates daily.
# The live price headline refreshes more often, but still cached briefly
# to respect the free-tier API's request limits.
FUNDAMENTALS_CACHE_HOURS = 6
PRICE_CACHE_HOURS = 3
LIVE_PRICE_CACHE_MINUTES = 20

# NOTE: this local SQLite file lives on Render's ephemeral filesystem and
# gets wiped on every redeploy. That's fine for these three tables, since
# they're just short-lived caches that re-fetch automatically. The one
# table that needs to survive deploys (bias_history) lives in Turso
# instead - see natgas/turso_db.py and natgas/history.py.
DB_PATH = os.path.join(os.path.dirname(__file__), "natgas.db")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS natgas_cache (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            fetched_at TEXT NOT NULL,
            data_json TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS price_cache (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            fetched_at TEXT NOT NULL,
            data_json TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_price_cache (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            fetched_at TEXT NOT NULL,
            data_json TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def _cached_or_fetch(db, table, fetch_fn, cache_hours, force_refresh):
    """Generic helper: return cached JSON data if fresh, else re-fetch and store."""
    row = db.execute(f"SELECT * FROM {table} WHERE id = 1").fetchone()
    stale = True
    if row is not None:
        fetched_at = datetime.fromisoformat(row["fetched_at"])
        age_hours = (datetime.now(timezone.utc) - fetched_at).total_seconds() / 3600
        stale = age_hours > cache_hours

    error = None
    if row is None or stale or force_refresh:
        try:
            data = fetch_fn()
            db.execute(
                f"INSERT INTO {table} (id, fetched_at, data_json) VALUES (1, ?, ?) "
                f"ON CONFLICT(id) DO UPDATE SET fetched_at = excluded.fetched_at, data_json = excluded.data_json",
                (datetime.now(timezone.utc).isoformat(), json.dumps(data)),
            )
            db.commit()
        except Exception as e:
            error = str(e)
            data = json.loads(row["data_json"]) if row is not None else None
    else:
        data = json.loads(row["data_json"])

    return data, error


@app.route("/")
def natgas_dashboard():
    """
    Natural gas fundamentals dashboard: storage vs 5-year average, weather
    vs normal, a bullish/bearish/neutral bias, a live price headline, and
    a table tracking each week's bias against what price actually did the
    following week. Add ?refresh=1 to force a fresh fetch of everything.
    """
    db = get_db()
    force_refresh = request.args.get("refresh") == "1"

    bias_data, bias_error = _cached_or_fetch(
        db, "natgas_cache", get_fundamental_bias, FUNDAMENTALS_CACHE_HOURS, force_refresh
    )
    price_history, price_error = _cached_or_fetch(
        db, "price_cache", lambda: fetch_price_history(days_back=180), PRICE_CACHE_HOURS, force_refresh
    )
    live_price, live_price_error = _cached_or_fetch(
        db, "live_price_cache", fetch_live_price, LIVE_PRICE_CACHE_MINUTES / 60, force_refresh
    )

    # bias_history lives in Turso, not the local db - if it's not set up
    # yet (or briefly unreachable), degrade quietly rather than breaking
    # the rest of the page, which works fine without it.
    comparison_table = []
    try:
        if bias_data is not None:
            record_bias_if_new(bias_data)
        comparison_table = get_comparison_table(price_history) if price_history else []
    except Exception:
        pass

    # Surface the first error found; a live-price hiccup shouldn't hide a
    # more important fundamentals error, but still shows something.
    error = bias_error or price_error or live_price_error

    return render_template(
        "natgas_dashboard.html",
        data=bias_data,
        price_history=price_history,
        live_price=live_price,
        comparison_table=comparison_table,
        error=error,
    )


# Initialize the database when the app starts (works for local run and Render/gunicorn)
init_db()

# Best-effort: set up the Turso bias_history table if credentials are
# configured. If not set up yet, the app still runs fine - the comparison
# table just stays empty until Turso is wired up.
try:
    init_turso_db()
except Exception as e:
    print(f"Turso not configured yet, bias history tracking disabled: {e}")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)

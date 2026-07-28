import os
import sqlite3
import json
from datetime import datetime, timezone
from flask import Flask, request, render_template, g
from natgas.scoring import get_fundamental_bias

app = Flask(__name__)

# How long a cached fundamentals result stays valid before re-fetching from
# EIA/NOAA. Storage reports only update once a week and weather data once a
# day, so there's no need to hit those APIs on every page view.
NATGAS_CACHE_HOURS = 6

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
    conn.commit()
    conn.close()


@app.route("/")
def natgas_dashboard():
    """
    Natural gas fundamentals dashboard: storage vs 5-year average, and
    weather (heating/cooling degree days) vs normal, combined into a
    bullish/bearish/neutral bias. Cached for NATGAS_CACHE_HOURS since
    the underlying data only updates weekly (storage) or daily (weather).
    Add ?refresh=1 to the URL to force a fresh fetch.
    """
    db = get_db()
    row = db.execute("SELECT * FROM natgas_cache WHERE id = 1").fetchone()

    force_refresh = request.args.get("refresh") == "1"
    stale = True
    if row is not None:
        fetched_at = datetime.fromisoformat(row["fetched_at"])
        age_hours = (datetime.now(timezone.utc) - fetched_at).total_seconds() / 3600
        stale = age_hours > NATGAS_CACHE_HOURS

    error = None
    if row is None or stale or force_refresh:
        try:
            data = get_fundamental_bias()
            db.execute(
                "INSERT INTO natgas_cache (id, fetched_at, data_json) VALUES (1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET fetched_at = excluded.fetched_at, data_json = excluded.data_json",
                (datetime.now(timezone.utc).isoformat(), json.dumps(data)),
            )
            db.commit()
        except Exception as e:
            error = str(e)
            # fall back to whatever is cached, even if stale, rather than showing nothing
            if row is not None:
                data = json.loads(row["data_json"])
            else:
                data = None
    else:
        data = json.loads(row["data_json"])

    return render_template("natgas_dashboard.html", data=data, error=error)


# Initialize the database when the app starts (works for local run and Render/gunicorn)
init_db()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)

"""
Tracks each week's fundamental bias (BULLISH/BEARISH/NEUTRAL) as it's
computed, keyed by the storage report period it was based on, so it can
later be compared against what price actually did in the following week.

Stored in Turso (see turso_db.py) specifically because this needs to
survive across Render redeploys, unlike the other caches on this
dashboard which are fine to lose and re-fetch.

This only starts accumulating from whenever the dashboard is first
deployed - there's no way to retroactively know what this app would have
said in prior weeks. The comparison table will show "Pending" for the
most recent entry until enough time has passed to know the following
week's price.
"""
from datetime import datetime, timezone, date, timedelta
from natgas.price_client import price_change_between
from natgas.turso_db import get_turso_client


def record_bias_if_new(bias_data):
    """Stores this week's bias, if we haven't already recorded one for this storage period."""
    period = bias_data["storage"]["latest_period"]
    with get_turso_client() as client:
        result = client.execute(
            "SELECT 1 FROM bias_history WHERE storage_period = ?", [period]
        )
        if not result.rows:
            client.execute(
                "INSERT INTO bias_history (storage_period, bias, score, recorded_at) VALUES (?, ?, ?, ?)",
                [period, bias_data["bias"], bias_data["score"], datetime.now(timezone.utc).isoformat()],
            )


def get_comparison_table(price_history):
    """
    Returns a list (most recent first) of:
        {"period": ..., "bias": ..., "score": ..., "change": {...} or None}
    "change" is None when there isn't yet a full week of price data after
    that period to compare against (i.e. this week's entry, freshly
    recorded).
    """
    with get_turso_client() as client:
        result = client.execute(
            "SELECT storage_period, bias, score FROM bias_history ORDER BY storage_period ASC"
        )
        rows = result.rows

    results = []
    for row in rows:
        period, bias, score = row[0], row[1], row[2]
        end_period = (date.fromisoformat(period) + timedelta(days=7)).isoformat()
        change = price_change_between(price_history, period, end_period) if price_history else None
        results.append({
            "period": period,
            "bias": bias,
            "score": score,
            "change": change,
        })

    return list(reversed(results))

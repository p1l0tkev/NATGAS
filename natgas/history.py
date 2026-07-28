"""
Tracks each week's fundamental bias (BULLISH/BEARISH/NEUTRAL) as it's
computed, keyed by the storage report period it was based on, so it can
later be compared against what price actually did in the following week.

This only starts accumulating from whenever the dashboard is first
deployed - there's no way to retroactively know what this app would have
said in prior weeks without reconstructing point-in-time historical data,
which isn't done here. The comparison table will show "Pending" for the
most recent entry until enough time has passed to know the following
week's price.
"""
from datetime import datetime, timezone, date, timedelta
from natgas.price_client import price_change_between


def record_bias_if_new(db, bias_data):
    """Stores this week's bias, if we haven't already recorded one for this storage period."""
    period = bias_data["storage"]["latest_period"]
    existing = db.execute(
        "SELECT 1 FROM bias_history WHERE storage_period = ?", (period,)
    ).fetchone()
    if existing is None:
        db.execute(
            "INSERT INTO bias_history (storage_period, bias, score, recorded_at) VALUES (?, ?, ?, ?)",
            (period, bias_data["bias"], bias_data["score"], datetime.now(timezone.utc).isoformat()),
        )
        db.commit()


def get_comparison_table(db, price_history):
    """
    Returns a list (most recent first) of:
        {"period": ..., "bias": ..., "score": ..., "change": {...} or None}
    "change" is None when there isn't yet a full week of price data after
    that period to compare against (i.e. this week's entry, freshly
    recorded).
    """
    rows = db.execute(
        "SELECT * FROM bias_history ORDER BY storage_period ASC"
    ).fetchall()

    results = []
    for row in rows:
        period = row["storage_period"]
        end_period = (date.fromisoformat(period) + timedelta(days=7)).isoformat()
        change = price_change_between(price_history, period, end_period)
        results.append({
            "period": period,
            "bias": row["bias"],
            "score": row["score"],
            "change": change,
        })

    return list(reversed(results))

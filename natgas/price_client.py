"""
Pulls the Henry Hub Natural Gas Spot Price (the standard "cash"/spot price
benchmark for US natural gas) from EIA's API - same api.eia.gov service
and API key you're already using for storage data.

Confirmed route: natural-gas/pri/fut (per EIA's own historical series
NG.RNGWHHD.D - "Henry Hub Natural Gas Spot Price, Daily"). The exact
facet value for "series" was NOT verified live the way REGION_CODE was
for storage - if fetch_price_history() returns empty or errors, check it
the same way we checked the storage region code:

    https://api.eia.gov/v2/natural-gas/pri/fut/facet/series?api_key=YOUR_KEY

in a browser, search for "Henry Hub" or "Spot", and update SERIES_ID below
to match.
"""
import os
from datetime import date, timedelta
import requests

EIA_API_KEY = os.environ.get("EIA_API_KEY", "")
EIA_BASE = "https://api.eia.gov/v2"

# Best-available guess based on EIA's classic series ID (NG.RNGWHHD.D) -
# verify against the URL in the docstring above if this doesn't work.
SERIES_ID = "RNGWHHD"


def fetch_price_history(days_back=180):
    """
    Returns daily Henry Hub spot price history, oldest first:
        [{"period": "2026-07-01", "price": 3.42}, ...]
    """
    if not EIA_API_KEY:
        raise RuntimeError("Set the EIA_API_KEY environment variable first.")

    start = (date.today() - timedelta(days=days_back)).isoformat()
    params = {
        "api_key": EIA_API_KEY,
        "frequency": "daily",
        "data[0]": "value",
        "facets[series][]": SERIES_ID,
        "sort[0][column]": "period",
        "sort[0][direction]": "asc",
        "start": start,
        "length": 5000,
    }
    resp = requests.get(f"{EIA_BASE}/natural-gas/pri/fut/data", params=params, timeout=20)
    resp.raise_for_status()
    rows = resp.json()["response"]["data"]

    return [{"period": r["period"], "price": float(r["value"])} for r in rows if r["value"] is not None]


def fetch_latest_price():
    """Returns the single most recent price point: {"period": ..., "price": ...}"""
    history = fetch_price_history(days_back=14)
    if not history:
        raise RuntimeError("No recent price data returned.")
    return history[-1]


def price_change_between(history, start_period, end_period):
    """
    Given a price history list, finds the closest available price on or
    after start_period and on or after end_period, and returns the
    dollar and percent change between them. Returns None if either side
    can't be found.
    """
    def closest_on_or_after(target):
        candidates = [h for h in history if h["period"] >= target]
        return candidates[0] if candidates else None

    start_point = closest_on_or_after(start_period)
    end_point = closest_on_or_after(end_period)
    if not start_point or not end_point or start_point == end_point:
        return None

    dollar_change = end_point["price"] - start_point["price"]
    pct_change = (dollar_change / start_point["price"]) * 100
    return {
        "start_period": start_point["period"],
        "start_price": start_point["price"],
        "end_period": end_point["period"],
        "end_price": end_point["price"],
        "dollar_change": round(dollar_change, 3),
        "pct_change": round(pct_change, 2),
    }


if __name__ == "__main__":
    print("Latest price:", fetch_latest_price())

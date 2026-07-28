"""
Fetches a live-ish (provider-delayed, roughly 15 minutes typical for free
market data) natural gas price from OilPriceAPI - separate from the EIA
historical data used for the trend chart, since EIA's official series is
end-of-day only and was showing prices over a week stale.

Get a free API key at: https://www.oilpriceapi.com (no credit card
required for the free tier). Note: free tier request limits are modest
(check your account for the current allowance) - this is cached for
LIVE_PRICE_CACHE_MINUTES in app.py to stay well within typical free-tier
limits rather than fetching on every page view.
"""
import os
import requests

OILPRICE_API_KEY = os.environ.get("OILPRICE_API_KEY", "")
OILPRICE_URL = "https://api.oilpriceapi.com/v1/prices/latest"


def fetch_live_price():
    """
    Returns: {"price": float, "unit": str, "timestamp": str}
    Raises RuntimeError if OILPRICE_API_KEY isn't set, or requests-related
    exceptions on network/API errors.
    """
    if not OILPRICE_API_KEY:
        raise RuntimeError("Set the OILPRICE_API_KEY environment variable first.")

    headers = {"Authorization": f"Bearer {OILPRICE_API_KEY}"}
    params = {"commodity": "NATURAL_GAS_USD"}
    resp = requests.get(OILPRICE_URL, headers=headers, params=params, timeout=15)
    resp.raise_for_status()
    payload = resp.json()["data"]

    return {
        "price": float(payload["price"]),
        "unit": payload.get("unit", "MMBtu"),
        "timestamp": payload.get("timestamp", ""),
    }


if __name__ == "__main__":
    print(fetch_live_price())

"""
Fetches a live-ish (provider-delayed, roughly 15 minutes typical for free
market data) natural gas price from OilPriceAPI - separate from the EIA
historical data used for the trend chart, since EIA's official series is
end-of-day only.

Get a free API key at: https://www.oilpriceapi.com (no credit card
required for the free tier - 200 requests/month).

Verified against OilPriceAPI's official docs (docs.oilpriceapi.com):
- Auth header format is "Token <key>", not "Bearer <key>"
- Commodity is selected via the `by_code` query parameter (not a URL
  path segment, and not a param named "commodity")
- Natural gas commodity code is NATURAL_GAS_USD

This is cached for LIVE_PRICE_CACHE_MINUTES in app.py to stay well within
the free tier's monthly request limit.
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

    # Per OilPriceAPI's official docs: auth header is "Token <key>" (not
    # "Bearer"), and the commodity is selected via the by_code query param.
    headers = {"Authorization": f"Token {OILPRICE_API_KEY}"}
    params = {"by_code": "NATURAL_GAS_USD"}
    resp = requests.get(OILPRICE_URL, headers=headers, params=params, timeout=15)
    resp.raise_for_status()
    payload = resp.json()["data"]

    return {
        "price": float(payload["price"]),
        "unit": payload.get("unit", "MMBtu"),
        # OilPriceAPI's documented examples use "created_at" in some places
        # and "timestamp" in others - check both so we don't end up blank.
        "timestamp": payload.get("created_at") or payload.get("timestamp", ""),
        "code": payload.get("code", ""),
        "type": payload.get("type", ""),
        "source": payload.get("source") or (payload.get("metadata") or {}).get("source", ""),
    }


if __name__ == "__main__":
    print(fetch_live_price())

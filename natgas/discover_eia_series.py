"""
Run this FIRST, once, before using eia_client.py.

EIA's API v2 uses a self-describing "metadata" system - calling a route
with no data query returns the list of valid facets (like which region
codes exist) instead of guessing them. This avoids silently pulling the
wrong series.

Usage:
    python discover_eia_series.py YOUR_EIA_API_KEY

Get a free API key at: https://www.eia.gov/opendata/register.php
"""
import sys
import json
import requests

def main():
    if len(sys.argv) < 2:
        print("Usage: python discover_eia_series.py YOUR_EIA_API_KEY")
        sys.exit(1)

    api_key = sys.argv[1]
    base = "https://api.eia.gov/v2"

    # Step 1: confirm the natural-gas/stor route and see its sub-routes
    print("=== Sub-routes under natural-gas/stor ===")
    resp = requests.get(f"{base}/natural-gas/stor", params={"api_key": api_key})
    print(json.dumps(resp.json(), indent=2)[:2000])

    # Step 2: for whichever sub-route looks like the weekly report (likely
    # 'wkly'), fetch its metadata to see the exact facet id for "Lower 48"
    print("\n=== Metadata for natural-gas/stor/wkly (adjust path if different above) ===")
    resp2 = requests.get(f"{base}/natural-gas/stor/wkly", params={"api_key": api_key})
    print(json.dumps(resp2.json(), indent=2)[:3000])

    print("\nLook for a facet (likely called 'duoarea' or 'area') whose "
          "description matches 'Lower 48 States' or 'U.S. Total'. Copy that "
          "exact facet value into REGION_CODE at the top of eia_client.py.")

if __name__ == "__main__":
    main()

"""
Pulls the EIA Weekly Natural Gas Storage Report and computes the "surprise"
metric traders actually watch: how far the current storage level sits
above or below the 5-year seasonal average for this time of year. This is
the same comparison EIA itself leads with in the published report
("...151 Bcf above the five-year average of 2,608 Bcf...").

Get a free API key at: https://www.eia.gov/opendata/register.php

REGION_CODE below (R48 = Lower 48 States) was confirmed live against
EIA's actual API facet data - see natgas/README.md for how that was
checked, in case EIA restructures their facets again in the future.
"""
import os
from datetime import date, timedelta
import requests

EIA_API_KEY = os.environ.get("EIA_API_KEY", "")
EIA_BASE = "https://api.eia.gov/v2"

# Confirmed live via discover_eia_series.py against EIA's actual facet data:
# the duoarea facet for natural-gas/stor/wkly returns codes R31, R32, R33,
# R34, R35 (the five WNGSR sub-regions) and R48 (their Lower 48 States
# total) - R48 is the one we want.
REGION_CODE = "R48"


def _eia_get(params, num_weeks=None, start_date=None):
    if not EIA_API_KEY:
        raise RuntimeError("Set the EIA_API_KEY environment variable first.")
    query = {
        "api_key": EIA_API_KEY,
        "frequency": "weekly",
        "data[0]": "value",
        "facets[duoarea][]": REGION_CODE,
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
    }
    if num_weeks:
        query["length"] = num_weeks
    if start_date:
        query["start"] = start_date
        query["length"] = 5000  # generous cap, ~5 years of weekly data is ~260 rows
    resp = requests.get(f"{EIA_BASE}/natural-gas/stor/wkly/data", params=query, timeout=20)
    resp.raise_for_status()
    rows = resp.json()["response"]["data"]
    return [{"period": r["period"], "value_bcf": float(r["value"])} for r in rows]


def fetch_latest_storage_reports(num_weeks=10):
    """Most recent `num_weeks` of weekly storage data, most recent first."""
    return _eia_get({}, num_weeks=num_weeks)


def fetch_historical_storage(years_back=5):
    """
    All weekly storage data from `years_back` years ago through today,
    oldest first - used to compute the 5-year seasonal average.
    """
    start = (date.today() - timedelta(days=365 * years_back + 14)).isoformat()
    rows = _eia_get({}, start_date=start)
    return sorted(rows, key=lambda r: r["period"])


def five_year_average_level(target_period, historical=None):
    """
    Returns the average storage LEVEL (Bcf) across the same calendar week
    in each of the prior 5 years, relative to `target_period` (a
    'YYYY-MM-DD' string - typically the latest report's period).

    This mirrors what EIA's own published report compares against.
    """
    if historical is None:
        historical = fetch_historical_storage(years_back=6)  # a little buffer

    target = date.fromisoformat(target_period)
    by_year = {}
    for row in historical:
        d = date.fromisoformat(row["period"])
        by_year.setdefault(d.year, []).append((d, row["value_bcf"]))

    matched_values = []
    for years_ago in range(1, 6):
        y = target.year - years_ago
        if y not in by_year:
            continue

        def days_apart(d):
            try:
                same_month_day = d.replace(year=target.year)
            except ValueError:
                same_month_day = d.replace(year=target.year, day=28)  # leap day edge case
            return abs((same_month_day - target).days)

        closest_date, closest_value = min(by_year[y], key=lambda t: days_apart(t[0]))
        matched_values.append(closest_value)

    if not matched_values:
        raise RuntimeError("Not enough historical data to compute a 5-year average.")

    return sum(matched_values) / len(matched_values)


def get_storage_surprise():
    """
    The main function to call. Returns a dict summarizing this week's
    storage report versus the 5-year average:
        - latest_period, latest_value_bcf, weekly_change_bcf
        - five_year_avg_level_bcf
        - level_vs_5yr_avg_bcf (positive = oversupplied = bearish)
    """
    recent = fetch_latest_storage_reports(num_weeks=2)
    latest, previous = recent[0], recent[1]
    weekly_change = latest["value_bcf"] - previous["value_bcf"]

    avg_level = five_year_average_level(latest["period"])

    return {
        "latest_period": latest["period"],
        "latest_value_bcf": latest["value_bcf"],
        "weekly_change_bcf": weekly_change,
        "five_year_avg_level_bcf": round(avg_level, 1),
        "level_vs_5yr_avg_bcf": round(latest["value_bcf"] - avg_level, 1),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(get_storage_surprise(), indent=2))

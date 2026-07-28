"""
Pulls population-weighted Heating/Cooling Degree Day data from NOAA's
Climate Prediction Center - free, public, no API key required.

Heating degree days (HDD) proxy winter heating demand (more HDD than
normal = more gas burned = bullish). Cooling degree days (CDD) proxy
summer air-conditioning demand (more CDD than normal = more gas burned
for electricity generation = bullish).

Source format is a fixed-width text report, not JSON - this parser is
written defensively (skips lines it can't confidently parse) but NOAA
could change their report format at any time. If parsing starts
returning no data, print the raw text (see `if __name__` block below)
and check whether the column layout changed.
"""
import re
import requests

HDD_URL = "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/cdus/degree_days/wsahddy.txt"
CDD_URL = "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/cdus/degree_days/wsacddy.txt"

# Forward-looking (next week) forecast products. The heating forecast
# report is broken out by heating fuel type (gas/oil/electric customers) -
# we want the "GAS HOME HEATING CUSTOMER WEIGHTED" national figure
# specifically, which sits just before that section header in the report.
# The cooling forecast report isn't broken out by fuel type (AC demand is
# overwhelmingly electric, not direct gas use), so we use its plain
# population-weighted national total instead.
HDD_FORECAST_URL = "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/cdus/degree_days/hfstwpws.txt"
CDD_FORECAST_URL = "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/cdus/degree_days/cfstwpws.txt"


def _parse_national_row(raw_text):
    """
    Each data line looks like:
        ALABAMA 169 15 -59 1466 -182 -24 -11 -2
        UNITED STATES 123 10 -20 2000 -100 50 -5 3
    (state/region name, then 8 numeric columns: week total, week deviation
    from normal, week deviation from last year, cumulative total,
    cumulative deviation from normal, cumulative deviation from last year,
    cumulative % deviation from normal, cumulative % deviation from last year)

    Returns the row for "UNITED STATES" as a dict, or None if not found.
    """
    for line in raw_text.splitlines():
        tokens = line.split()
        if len(tokens) < 9:
            continue
        # last 8 tokens must all be numeric (int or the -999 sentinel)
        numeric_part = tokens[-8:]
        if not all(re.fullmatch(r"-?\d+", t) for t in numeric_part):
            continue
        name = " ".join(tokens[:-8]).strip().upper()
        if name == "UNITED STATES":
            nums = [int(t) for t in numeric_part]
            return {
                "week_total": nums[0],
                "week_dev_from_normal": nums[1],
                "week_dev_from_last_year": nums[2],
                "cumulative_total": nums[3],
                "cumulative_dev_from_normal": nums[4],
                "cumulative_dev_from_last_year": nums[5],
                "cumulative_pct_dev_from_normal": nums[6],
                "cumulative_pct_dev_from_last_year": nums[7],
            }
    return None


def _parse_national_row_before_marker(raw_text, marker):
    """
    Same as _parse_national_row, but only searches the portion of the text
    before `marker` - used to get the fuel-type-specific national row from
    the heating forecast report, which repeats "UNITED STATES" once per
    fuel-type section (gas, then oil, then electric).
    """
    idx = raw_text.find(marker)
    section = raw_text[:idx] if idx != -1 else raw_text
    return _parse_national_row(section)


def fetch_national_hdd():
    """Returns this week's national population-weighted HDD deviation data."""
    resp = requests.get(HDD_URL, timeout=15)
    resp.raise_for_status()
    row = _parse_national_row(resp.text)
    if row is None:
        raise RuntimeError(
            "Could not find a 'UNITED STATES' row in the HDD report. "
            "NOAA may have changed the format - run this file directly "
            "to inspect the raw text."
        )
    return row


def fetch_national_cdd():
    """Returns this week's national population-weighted CDD deviation data."""
    resp = requests.get(CDD_URL, timeout=15)
    resp.raise_for_status()
    row = _parse_national_row(resp.text)
    if row is None:
        raise RuntimeError(
            "Could not find a 'UNITED STATES' row in the CDD report. "
            "NOAA may have changed the format - run this file directly "
            "to inspect the raw text."
        )
    return row


def fetch_forecast_hdd():
    """
    Returns NEXT WEEK's forecasted national heating degree days, weighted
    specifically for gas heating customers - same field structure as
    fetch_national_hdd() (week_total, week_dev_from_normal, etc.), just
    forward-looking instead of observed.
    """
    resp = requests.get(HDD_FORECAST_URL, timeout=15)
    resp.raise_for_status()
    row = _parse_national_row_before_marker(resp.text, "GAS HOME HEATING CUSTOMER WEIGHTED REGION")
    if row is None:
        raise RuntimeError(
            "Could not find the gas-weighted 'UNITED STATES' forecast row "
            "in the HDD forecast report. NOAA may have changed the format."
        )
    return row


def fetch_forecast_cdd():
    """
    Returns NEXT WEEK's forecasted national cooling degree days
    (population-weighted - no fuel-type breakdown exists for cooling).
    """
    resp = requests.get(CDD_FORECAST_URL, timeout=15)
    resp.raise_for_status()
    row = _parse_national_row(resp.text)
    if row is None:
        raise RuntimeError(
            "Could not find a 'UNITED STATES' row in the CDD forecast "
            "report. NOAA may have changed the format."
        )
    return row


if __name__ == "__main__":
    print("=== National HDD (heating demand, this week) ===")
    print(fetch_national_hdd())
    print("\n=== National CDD (cooling demand, this week) ===")
    print(fetch_national_cdd())
    print("\n=== Forecasted HDD (gas-weighted, next week) ===")
    print(fetch_forecast_hdd())
    print("\n=== Forecasted CDD (next week) ===")
    print(fetch_forecast_cdd())

"""
Combines the storage surprise (eia_client), current-week weather deviation,
and NEXT WEEK's forecasted weather deviation (weather_client) into a
single, transparent bullish/bearish/neutral bias.

This is intentionally a simple, readable rule-based score - not a trained
model. With one season of data, there isn't enough history to responsibly
fit and validate a statistical/ML model without a serious risk of just
fitting noise. This gives you a clear, inspectable "why" behind the bias
instead, which you can sanity-check against your own market knowledge and
adjust the thresholds for over time as you see how it performs.

Scoring logic (each factor contributes -1, 0, or +1 to a total score):
    Storage vs 5-year average:
        more than 100 Bcf ABOVE average -> bearish (-1)  [oversupplied]
        more than 100 Bcf BELOW average -> bullish (+1)  [undersupplied]
        otherwise -> neutral (0)

    Heating degree days vs normal, THIS week (winter demand proxy):
        significantly above normal (colder) -> bullish (+1)
        significantly below normal (warmer) -> bearish (-1)
        otherwise -> neutral (0)

    Cooling degree days vs normal, THIS week (summer demand proxy):
        significantly above normal (hotter) -> bullish (+1)
        significantly below normal (cooler) -> bearish (-1)
        otherwise -> neutral (0)

    Heating degree days vs normal, NEXT week forecast (gas-weighted):
        forecast significantly above normal (colder coming) -> bullish (+1)
        forecast significantly below normal (warmer coming) -> bearish (-1)
        otherwise -> neutral (0)

    Cooling degree days vs normal, NEXT week forecast:
        forecast significantly above normal (hotter coming) -> bullish (+1)
        forecast significantly below normal (cooler coming) -> bearish (-1)
        otherwise -> neutral (0)

Total score ranges from -5 to +5 (5 factors).
Total score of +3 or more -> BULLISH bias
Total score of -3 or less -> BEARISH bias
Otherwise -> NEUTRAL / mixed
"""
from natgas import eia_client, weather_client

STORAGE_THRESHOLD_BCF = 100
DEGREE_DAY_THRESHOLD = 15  # deviation from normal, in degree-days for the week
BULLISH_SCORE_THRESHOLD = 3
BEARISH_SCORE_THRESHOLD = -3


def _storage_score(storage):
    diff = storage["level_vs_5yr_avg_bcf"]
    if diff > STORAGE_THRESHOLD_BCF:
        return -1, f"Storage is {diff:+.0f} Bcf vs 5-yr avg (oversupplied) -> bearish"
    elif diff < -STORAGE_THRESHOLD_BCF:
        return 1, f"Storage is {diff:+.0f} Bcf vs 5-yr avg (undersupplied) -> bullish"
    else:
        return 0, f"Storage is {diff:+.0f} Bcf vs 5-yr avg -> within normal range, neutral"


def _hdd_score(hdd, label="this week"):
    dev = hdd["week_dev_from_normal"]
    if dev > DEGREE_DAY_THRESHOLD:
        return 1, f"Heating degree days ({label}) {dev:+d} vs normal (colder than normal) -> bullish"
    elif dev < -DEGREE_DAY_THRESHOLD:
        return -1, f"Heating degree days ({label}) {dev:+d} vs normal (warmer than normal) -> bearish"
    else:
        return 0, f"Heating degree days ({label}) {dev:+d} vs normal -> neutral"


def _cdd_score(cdd, label="this week"):
    dev = cdd["week_dev_from_normal"]
    if dev > DEGREE_DAY_THRESHOLD:
        return 1, f"Cooling degree days ({label}) {dev:+d} vs normal (hotter than normal) -> bullish"
    elif dev < -DEGREE_DAY_THRESHOLD:
        return -1, f"Cooling degree days ({label}) {dev:+d} vs normal (cooler than normal) -> bearish"
    else:
        return 0, f"Cooling degree days ({label}) {dev:+d} vs normal -> neutral"


def get_fundamental_bias():
    """
    Fetches fresh storage + current-week weather + next-week forecast data
    and returns a full summary dict:
        {
            "bias": "BULLISH" | "BEARISH" | "NEUTRAL",
            "score": int,
            "reasons": [str, ...],
            "storage": {...},
            "hdd": {...},
            "cdd": {...},
            "hdd_forecast": {...},
            "cdd_forecast": {...},
        }
    """
    storage = eia_client.get_storage_surprise()
    hdd = weather_client.fetch_national_hdd()
    cdd = weather_client.fetch_national_cdd()
    hdd_forecast = weather_client.fetch_forecast_hdd()
    cdd_forecast = weather_client.fetch_forecast_cdd()

    s_score, s_reason = _storage_score(storage)
    h_score, h_reason = _hdd_score(hdd, "this week")
    c_score, c_reason = _cdd_score(cdd, "this week")
    hf_score, hf_reason = _hdd_score(hdd_forecast, "next week forecast")
    cf_score, cf_reason = _cdd_score(cdd_forecast, "next week forecast")

    total = s_score + h_score + c_score + hf_score + cf_score
    if total >= BULLISH_SCORE_THRESHOLD:
        bias = "BULLISH"
    elif total <= BEARISH_SCORE_THRESHOLD:
        bias = "BEARISH"
    else:
        bias = "NEUTRAL"

    return {
        "bias": bias,
        "score": total,
        "reasons": [s_reason, h_reason, c_reason, hf_reason, cf_reason],
        "storage": storage,
        "hdd": hdd,
        "cdd": cdd,
        "hdd_forecast": hdd_forecast,
        "cdd_forecast": cdd_forecast,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(get_fundamental_bias(), indent=2))

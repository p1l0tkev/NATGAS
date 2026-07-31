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

Scoring logic:
    Storage vs 5-year average (weight 1.0):
        more than 100 Bcf ABOVE average -> bearish (-1)  [oversupplied]
        more than 100 Bcf BELOW average -> bullish (+1)  [undersupplied]
        otherwise -> neutral (0)

    Heating degree days vs normal, THIS week (weight 1.0 - direct demand,
    a large share of US heating burns gas directly):
        significantly above normal (colder) -> bullish (+1)
        significantly below normal (warmer) -> bearish (-1)
        otherwise -> neutral (0)

    Cooling degree days vs normal, THIS week (weight 0.5 - indirect demand
    only, via electricity generation. Hotter weather raises AC-driven
    power demand, and gas is the largest US electricity fuel source, but
    this link is noisier than heating: how much of that marginal power
    comes from gas varies by region/season, and summer is also when solar
    generation is highest, which can offset some of the extra demand):
        significantly above normal (hotter) -> bullish (+0.5)
        significantly below normal (cooler) -> bearish (-0.5)
        otherwise -> neutral (0)

    Heating degree days vs normal, NEXT week forecast (weight 1.0, same
    reasoning as this week's HDD):
        forecast significantly above normal (colder coming) -> bullish (+1)
        forecast significantly below normal (warmer coming) -> bearish (-1)
        otherwise -> neutral (0)

    Cooling degree days vs normal, NEXT week forecast (weight 0.5, same
    reasoning as this week's CDD):
        forecast significantly above normal (hotter coming) -> bullish (+0.5)
        forecast significantly below normal (cooler coming) -> bearish (-0.5)
        otherwise -> neutral (0)

Maximum possible score is +4.0 (1 + 1 + 0.5 + 1 + 0.5), minimum -4.0.
Total score of +2.5 or more -> BULLISH bias
Total score of -2.5 or less -> BEARISH bias
Otherwise -> NEUTRAL / mixed
"""
from natgas import eia_client, weather_client

STORAGE_THRESHOLD_BCF = 100
DEGREE_DAY_THRESHOLD = 15  # deviation from normal, in degree-days for the week - used for routine scoring
ALERT_THRESHOLD = 30  # a higher bar reserved for a standalone "extreme weather" alert box
CDD_WEIGHT = 0.5  # cooling degree days count for half a heating degree day's weight
BULLISH_SCORE_THRESHOLD = 2.5
BEARISH_SCORE_THRESHOLD = -2.5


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
        return CDD_WEIGHT, f"Cooling degree days ({label}) {dev:+d} vs normal (hotter than normal, raises electricity demand for AC - gas is the largest US power-generation fuel, though this link is weaker/noisier than direct heating demand) -> mildly bullish"
    elif dev < -DEGREE_DAY_THRESHOLD:
        return -CDD_WEIGHT, f"Cooling degree days ({label}) {dev:+d} vs normal (cooler than normal, lowers electricity demand for AC) -> mildly bearish"
    else:
        return 0, f"Cooling degree days ({label}) {dev:+d} vs normal -> neutral"


def _weather_alerts(hdd_forecast, cdd_forecast):
    """
    Flags NEXT WEEK's forecast when it's genuinely extreme (beyond
    ALERT_THRESHOLD), not just routinely above/below normal. Returns a
    list of short alert strings - empty if nothing stands out.
    """
    alerts = []
    hdd_dev = hdd_forecast["week_dev_from_normal"]
    cdd_dev = cdd_forecast["week_dev_from_normal"]

    if hdd_dev > ALERT_THRESHOLD:
        alerts.append(f"❄ Cold snap expected next week ({hdd_dev:+d} heating degree-days vs normal) — likely to boost heating demand")
    elif hdd_dev < -ALERT_THRESHOLD:
        alerts.append(f"Unusually mild weather expected next week ({hdd_dev:+d} heating degree-days vs normal) — likely to reduce heating demand")

    if cdd_dev > ALERT_THRESHOLD:
        alerts.append(f"🔥 Intense heat expected next week ({cdd_dev:+d} cooling degree-days vs normal) — likely to boost cooling-driven demand")
    elif cdd_dev < -ALERT_THRESHOLD:
        alerts.append(f"Unusually cool weather expected next week ({cdd_dev:+d} cooling degree-days vs normal) — likely to reduce cooling-driven demand")

    return alerts


def get_fundamental_bias():
    """
    Fetches fresh storage + current-week weather + next-week forecast data
    and returns a full summary dict:
        {
            "bias": "BULLISH" | "BEARISH" | "NEUTRAL",
            "score": float,  # e.g. -4.0 to +4.0, in 0.5 increments due to CDD weighting
            "reasons": [str, ...],
            "alerts": [str, ...],  # empty unless next week's forecast is genuinely extreme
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

    alerts = _weather_alerts(hdd_forecast, cdd_forecast)

    return {
        "bias": bias,
        "score": total,
        "reasons": [s_reason, h_reason, c_reason, hf_reason, cf_reason],
        "alerts": alerts,
        "storage": storage,
        "hdd": hdd,
        "cdd": cdd,
        "hdd_forecast": hdd_forecast,
        "cdd_forecast": cdd_forecast,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(get_fundamental_bias(), indent=2))

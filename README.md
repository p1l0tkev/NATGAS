# NATGAS
### by Kevin. B

A simple, transparent dashboard giving a broad bullish/bearish/neutral
read on natural gas fundamentals - combining the EIA Weekly Natural Gas
Storage Report (vs its 5-year average) and NOAA weather demand data
(heating/cooling degree days vs normal) into one score with a plain-English
explanation for each factor.

This is meant to be used *alongside* your own trading decisions, not as
an automated trading signal.

## Setup
See `natgas/README.md` for full setup instructions, including getting a
free EIA API key and deploying to Render.

## Files
- `app.py` - the Flask app (single homepage route)
- `natgas/eia_client.py` - fetches and processes EIA storage data
- `natgas/weather_client.py` - fetches NOAA degree-day data
- `natgas/scoring.py` - combines both into a bullish/bearish/neutral bias
- `natgas/discover_eia_series.py` - one-time helper to verify EIA API facets
- `templates/natgas_dashboard.html` - the dashboard page
- `requirements.txt` - Python dependencies
- `Procfile` - tells Render how to start the app

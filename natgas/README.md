# Natural Gas Fundamentals Dashboard

A standalone page giving a broad bullish/bearish/neutral read on natural
gas fundamentals, meant to be used *alongside* your own trading decisions.

## What it's actually doing (read this before trusting it)

This combines three real, free, official data sources into a simple,
transparent scoring rule:

1. **EIA Weekly Natural Gas Storage Report** - compares the current
   storage level to the 5-year seasonal average for the same week
   (computed from real historical EIA data, not a hardcoded number).
   More storage than average = oversupplied = bearish. Less = bullish.
2. **NOAA Climate Prediction Center degree-day data, this week** -
   population-weighted heating degree days (winter demand proxy) and
   cooling degree days (summer demand proxy), each compared to their
   normal seasonal value.
3. **NOAA Climate Prediction Center degree-day FORECAST, next week** -
   the same comparison, but forward-looking: heating degree days
   forecast specifically weighted for gas heating customers, and cooling
   degree days forecast. This matters because natural gas prices are
   forward-looking - the market reacts to what weather is expected to do,
   not just what it already did.

Five factors are combined into a score from -5 to +5 with a plain
BULLISH / BEARISH / NEUTRAL label and a written "why" for each factor -
you can see exactly what's driving the label, not just trust a black box.

**This is a heuristic, not a validated trading model.** It has not been
backtested against historical price data to confirm the scoring thresholds
(100 Bcf, 15 degree-days) actually correlate with subsequent price moves -
those are reasonable starting points based on how the market generally
talks about "significant" storage surprises, not numbers derived from
statistical analysis. Treat the label as a summary of what's happening in
the fundamentals, not a signal to act on by itself.

## Setup

### Step 1: Get a free EIA API key
Register at https://www.eia.gov/opendata/register.php (instant, no
approval wait).

### Step 2: Region code (already verified — R48)
The region code has been confirmed against EIA's live API: `REGION_CODE =
"R48"` in `eia_client.py`, which corresponds to the Lower 48 States total
(the five WNGSR sub-regions are R31-R35, with R48 as their combined
total). No action needed here unless EIA restructures their facets in the
future — if the dashboard ever starts returning empty storage data, re-run
`discover_eia_series.py` and check
`https://api.eia.gov/v2/natural-gas/stor/wkly/facet/duoarea?api_key=YOUR_KEY`
in a browser to see if the codes changed.

### Step 3: Verify the price series ID, if the chart doesn't load
The price chart uses EIA's Henry Hub spot price series (route
`natural-gas/pri/fut`, series ID guessed as `RNGWHHD` based on EIA's
classic series naming). This was **not** verified live the way the
storage region code was. If the page shows no chart or a price-related
error, check it the same way you checked the storage region code:

1. Open in a browser (swap in your real key):
   ```
   https://api.eia.gov/v2/natural-gas/pri/fut/facet/series?api_key=YOUR_KEY
   ```
2. Search the page for "Henry Hub" or "Spot"
3. If the id differs from `RNGWHHD`, update `SERIES_ID` at the top of
   `natgas/price_client.py` to match, then redeploy.

### Step 4: Get a free OilPriceAPI key (for the live-ish price headline)
Sign up at https://www.oilpriceapi.com for a free-tier key (no credit
card required for the free tier). This powers the "live" price shown at
the top of the page, typically delayed by around 15 minutes rather than
end-of-day like EIA's data. Free-tier request limits are modest, so this
is cached for 20 minutes on the app's side - check your OilPriceAPI
account dashboard for your exact current limit if you're visiting the
page very frequently.

### Step 5: Set up Turso (for bias history that survives redeploys)
Render's free tier wipes its local filesystem on every redeploy, which
was silently deleting your week-over-week bias tracking. Turso is a free,
hosted SQLite-compatible database that lives outside Render, so this data
survives.

1. Go to https://turso.tech and sign up free (no credit card required for
   the free tier)
2. Create a new database (their dashboard walks you through it - a
   default region is fine)
3. From your database's page, get two things:
   - The **database URL** (starts with `libsql://`)
   - An **auth token** (there's usually a "Create Token" button)

### Step 6: Set the environment variables on Render
In your Render dashboard, under your web service's Environment tab, add:
- Key: `EIA_API_KEY` — Value: (the key from step 1)
- Key: `OILPRICE_API_KEY` — Value: (the key from step 4)
- Key: `TURSO_DATABASE_URL` — Value: (from step 5, starts with `libsql://`)
- Key: `TURSO_AUTH_TOKEN` — Value: (from step 5)

(NOAA's degree-day data needs no key - it's a public text report.)

### Step 7: Deploy
This is already wired into `app.py` as the homepage. Upload this updated
code to your GitHub repo (delete the old files there and re-upload, or use
git commands if you're comfortable with them) - Render will auto-redeploy
from your connected repo.

Visit `https://your-app.onrender.com` once it's live.

## How refreshing works
Data is cached for 6 hours (storage only updates weekly, weather roughly
daily, so there's no need to hit the APIs constantly). Visit `/?refresh=1`
to force an immediate refresh.

## Limitations worth knowing
- The 5-year average is computed by matching the closest calendar date in
  each of the prior 5 years from EIA's historical data - a reasonable
  approximation of what EIA's own published average represents, but not
  necessarily identical to EIA's own internal calculation methodology.
- Degree-day thresholds (15 units) and storage thresholds (100 Bcf) are
  starting points you should adjust based on your own read of what counts
  as "significant" once you've watched this run for a few weeks/months.
- This does not know about LNG export capacity changes, production levels,
  pipeline outages, or any other fundamental driver beyond storage and
  weather - all real factors that move natgas prices and aren't captured
  here.
- The "bias vs. actual price" table only starts recording from whenever
  this dashboard is first deployed - it has no way to know what the bias
  would have said in prior weeks, so don't expect a long track record
  right away. It builds up one row per week from here forward. Note: any
  entries recorded before Turso was set up are gone for good (they lived
  on Render's local disk, which gets wiped on every redeploy) - this
  isn't recoverable, but going forward, entries stored in Turso will
  persist properly.

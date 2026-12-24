# TradeBull 2.35 | Offline research

Open replay.html for the primary reserved sample, validation.html for previously studied periods, confirmation.html for the second reserve, or combined.html for the separately selected BTC 2.35 and XAU 2.30 pairing. Select the market, choose an exit type and press Play. The 21 pre-entry candles show the prior reference range and signal candle. The first five seconds of confirmation on 2.35 occur between that candle and entry. Paths retain the final fill and stop changes and sample other quotes at roughly one-second intervals. No connection to an account.

## What runs
TradeBullShadow.mq5 under final235 is an observation-only M1 build for BTCUSDm and XAUUSDm. It has no order API. The model score estimates USD per 0.01 lot under historical assumptions. The research threshold ranks setups and includes negative expectations. A passing observation is not permission to trade. The source contains separate model coefficients for each symbol. The compiled build was never launched. Do not attach older baseline fixtures to MT5.

Three-bar returns on M5 and M15 use the difference between the most recent completed close and the close three periods earlier, normalized by 14-period M1 ATR. M1 conditions use a 20-bar range and ten-bar mean, a minimum directional body, close location and a wick or breakout. Tick confirmation uses the first quote from five seconds through just before ten seconds of the new minute. Require cost at most 22% of ATR and 25% of initial stop distance plus symbol-specific spread limits. The model uses eleven features listed in engine.py. Separate ridge models fit all eligible 2025 candidate outcomes, including overlapping hypothetical setups. Portfolios enforce one trade per symbol, 30 minutes of recovery after three losses and a daily closed-loss cap. Full feature and score checks on primary candidates are in independent.py.

The 2.35 stop starts at 1.1 ATR within price bounds, target at 1.5 ATR capped at 180 for BTC or 6 for gold. Fade means giving back at least 45% of the best gain after reaching 0.4 ATR and 15 seconds. Stall means failure to reach 0.2 ATR by 45 seconds. Trailing starts at 0.8 ATR. Fixed comparisons retain the initial levels and 90-second limit and omit adaptive actions.

## Reproduction
Use Python with NumPy and pandas plus Node.js on PATH. Run from the extracted archive root. These checks need no downloaded ticks.

```
python final235/check.py
python final230/test_policy.py
python final235/report.py holdout blind10 blind11 blind12
python final235/report.py confirmation blind07 blind08 blind09
python final235/hybrid.py
node final235/check_view.cjs replay.html
node final235/check_view.cjs combined.html
```

The model can be refit with python final235/model.py fit from bundled development candidate caches. Keep the frozen weights for reproduction. The compiled source was generated with build.py. To run the quote-level pipeline fetch the twelve historical archives, check their hashes against final235/archives.csv, then run the conversion and scoring commands.

```
python final235/fetch.py
python final235/confirm_fetch.py
python final235/convert2024.py 07 08 09 10 11 12
python final235/gold2024.py 07 08 09 10 11 12
python final235/pipeline.py
python final235/independent.py
python final235/confirm.py
```

Historical price archives are excluded. Rebuilding validation charts requires original 2026 archive caches. All listed USD results are hypothetical. The Python implementation uses the same intended settings as the MQL observer, but testing was offline, without native fills, calendar events, live latency or an account-specific fee schedule. News and disconnection behavior may differ. Cost stresses change charges and portfolio eligibility while keeping signal filters fixed.


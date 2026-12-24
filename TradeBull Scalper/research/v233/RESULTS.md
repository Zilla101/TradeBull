# TradeBull v2.33 | Hold for research

No deployment. The frozen version failed its requirement for positive results on both instruments after stress costs and after removing the best day. The active scalper was left unchanged. The compiled shadow build has no order API. Open replay.html and press Play to inspect completed trades, or regression.html for the larger sample.

## Previously unused historical windows

[Exness tick archives](https://www.exness.com/tick-history/) for BTCUSDm and XAUUSDm. April 8–30, May 8–31 and June 8–30, 2025 UTC, first seven days reserved for initialization each month. These dates precede development windows. They measure historical generalization only. 51,997,289 post-warmup quotes across both instruments. All builds use the same archived feed and simulated portfolio rules.

| Build | Trades | Win rate | BTC net | Gold net | Pair net | Closed drawdown | May pair |
|---|---:|---:|---:|---:|---:|---:|---:|
|2.30|131|50.38%|-5.25|-2.73|-7.98|30.55|+9.42|
|2.31|713|48.39%|0 trades|-225.67|-225.67|249.90|-25.41|
|2.32|296|38.18%|-20.46|-123.59|-144.05|150.80|-52.31|
|2.33|349|51.86%|+1.20|-43.79|-42.59|64.74|-2.26|

Simulated USD at 0.01 lot per position. One position per symbol, 30-minute pause after three losses, current bid and ask plus ten points round trip. Closed drawdown excludes open losses. Two v2.31 and three v2.32 trade paths encountered quote gaps, with uncertain outcomes excluded. No v2.33 unresolved trades. The archive has out-of-order day blocks in BTC April and June, restored by stable timestamp ordering. BTC April 28 is missing. June contains 30,290 adjacent identical BTC quotes, retained across versions. May contains ten. No synthetic prices. Gold includes weekend and holiday breaks.

v2.33 lost $41.63 in April, lost $2.26 in May and gained $1.30 in June. Profit factor 0.837. Removing the best day yields −$50.20. Changing the allowance to zero, five or ten cents per completed ticket gave −$39.11, −$56.56 and −$71.24 respectively. Costs change loss streaks and subsequent eligibility. A descriptive 10,000-draw active-day bootstrap produced a central 95% range of −$106.51 to +$20.26. This ignores serial dependence and model selection. There is no reliable evidence of profitability.

## Why

- BTC checks a directional breakout past 20 prior completed one-minute bars, EMA alignment and quote activity. Only 65 of 98,863 evaluated minutes passed the activity threshold alone. Two full signals survived and cost blocked one. The only position hit TP. No defensible BTC win-rate estimate is possible. Removing activity would permit 226 pre-portfolio entries. This diagnostic was performed after scoring.
- Gold uses a trend pullback near the 21 EMA with volatility and room to the previous range boundary. The 85 TP fills made $168.93. The 100 SL fills lost $146.99 as a group, although 39 were profitable after the stop moved. The 163 timeouts lost $65.73. Removing losing outcomes after seeing them would be hindsight.
- At the same gold entry and exit times, midpoint movement was worth about +$17.95. Spread and capping favorable overshoots at target consumed $58.32, then allowance and rounding took the result to −$43.79. Midpoints are diagnostic and cannot be assumed executable. Gold mean executable returns at 15, 30, 60 and 120 seconds were −$0.184, −$0.191, −$0.142 and −$0.103 ignoring strategy exits. The 60-second sample lacked one usable quote.
- One independent raw-quote audit matched all 349 completed v2.33 entries and exits. The translated scalar tests cover buy and sell symmetry, invalid quotes, drift, cost, stale inputs, targets, stops, timeouts, recovery and trail behavior. The offline risk suite passed eight scenarios. Native MT5 and broker execution remain untested for this build.

## Earlier development windows

14 monthly windows from July 2025 through August 2026, with available coverage only. Pair net was −$172.61 for v2.30, −$393.00 for v2.31, −$354.52 for v2.32 and −$177.08 for v2.33. The last result comprised 464 BTC trades at −$58.70 and 1,327 gold trades at −$118.38. One gold path was incomplete. These windows are descriptive and overlap prior research. See README for sources and reproduction.
A separate BTC-only development test removed the activity requirement. Trades rose from 464 to 2,576, the win rate fell from 36.21% to 34.43%, and the loss widened from $58.70 to $472.66. This change was rejected. Future research should test whether executable movement covers costs before choosing a new signal, using fresh data.

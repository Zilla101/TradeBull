# TradeBull 2.32 · BTCUSD and XAUUSD
23 December 2026 · Offline research · Keep Phase 1 open

The new rules improved on v2.31 by $104.51 and fell $6.46 short of v2.30 on the reserved dates. Every combined version lost money. The existing execution bot was left untouched. No terminal run or orders were used.

## Unseen historical quotes

The [Exness tick archives](https://www.exness.com/tick-history/) supplied 44,554,584 scored quotes on July 8–31, August 8–31 and September 8–30, 2025 UTC. Rules were frozen before these files were scored. These historical dates predate development. The first seven days of each month warm the indicators. The last 15 minutes are for exits. BTC is missing August 30. Repeating all three comparisons through August 29 for that month left all three headline results unchanged. Quotes are public historical data and can differ from the demo feed.

| Build | Trades | Win rate | BTC USD | Gold USD | Pair USD | Max closed drawdown USD | Unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|
|2.30|162|32.72%|−29.07|−21.70|−50.77|58.56|0|
|2.31 combined|431|47.10%|0.00|−161.74|−161.74|174.15|1|
|2.32|256|41.41%|−27.88|−29.35|−57.23|87.03|1|

v2.31 had zero BTC fills. The cost check rejected 5,216 of its 5,246 BTC proposals. The remaining 30 failed timing or drift checks. Its separate gold momentum experiment lost $30.66, despite gaining $216.33 on the earlier windows. Zero fills do not demonstrate low risk.

v2.32 lost $16.25 in July, $32.16 in August and $8.82 in September. It averaged −$0.224 per completed ticket, with a profit factor of 0.760. Removing the best day left −$76.72. Across 10,000 resamples of active days the middle 95% ranged from −$128.55 to +$17.94. This assumes independent days and is exploratory.

## What was implemented

[Adam Shazly’s screenshots](https://x.com/shazlyka/status/2135430270136594823) show part of a Pine indicator. The MQL5 implementation is an independent interpretation. No private source was obtained. The 38.2–61.8% band, rejection rule and combination below are assumptions because parts of the screenshots are cropped.

- Work from closed M5 candles and the last 48 completed M15 candles. Compare EMA9 with EMA21 on M15. A five-minute close must cross EMA9 in the trend direction.
- Accept a close inside the Fibonacci band, a rejection near the previous available daily low for longs or high for shorts, or both. The wick may approach within half an ATR or cross the level. The close must return inside by at most one ATR. Check room to the opposite daily level.
- Draw the previous high and low, swing extremes, 38.2%, 50% and 61.8% lines and last virtual entry, SL and TP. The observer expects an M1 host chart. Daily bars use broker D1 in MQL and UTC in replay.
- Risk uses 1.5 times M5 ATR14 with existing caps, initial TP at twice that risk, an adaptive trailing stop and a 15-minute timeout. One virtual 0.01 lot ticket per symbol. Independent 30-minute pauses after three losses and a shared $300 realized daily loss limit. Spread and cost thresholds differ by instrument. A stop can close profitably after trailing.

## What helped

Each branch was replayed separately, including signals where both conditions passed. Totals therefore cannot be added. All branches retain the opposing daily level check.

| Variant | Completed | Net USD |
|---|---:|---:|
|EMA control without either entry requirement|1,534|−171.28|
|Fibonacci zone|246|−58.47|
|Previous-day rejection|21|+2.81|
|Either condition|256|−57.23|

The rejection setup produced +$4.58 on 16 gold trades and −$1.77 on five BTC trades. Without its best day the combined gain falls to $0.05. On the earlier 11 windows the same setup lost $21.39. The full 2.32 build lost $297.29 there versus $121.84 for 2.30 and $231.26 for 2.31. Lower total losses than the EMA control mainly reflect trading less. The control lost $0.112 per ticket compared with $0.224 for the combined build.

BTC won 17/83, with 16 TP exits, 65 stops and two timeouts. Gold won 89/173, with one TP, 58 stops and 114 timeouts. After scoring, an exploratory test set gold targets to one and 1.5 times initial risk. They produced 31 and nine TP exits but lost $23.32 and $16.93 respectively. All three tested BTC distances also lost money. The observer retains the original 2R target.

## Verification and limits

The baseline uses bid/ask fills plus ten points of round-trip allowance, rounded per ticket. Spread alone produced −$55.40 for v2.32. Replacing the allowance with $0.05 produced −$68.20. Tick gaps over one minute invalidate open observations and block the symbol for that day. An experimental guard based on the last long market break removed the unresolved gold observation and produced −$57.90. It cannot predict holiday hours. It is packaged separately.

All builds were compared using offline translations and simulated fills. We checked price order, OHLC, tick counts, indicator prefix stability, chronological risk handling, no same-symbol overlap, ledger totals and exit prices. Both v2.32 observer variants compiled with zero errors and warnings. No live chart, broker fills, actual commissions, calendar availability, swaps, connection recovery or execution latency were tested. The gold observer can block news or unavailable calendar data. Reported drawdown uses closed trades only. The evidence does not support deployment or increased sizing.


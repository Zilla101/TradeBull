# TradeBull 2.30 · Phase 1 review
23 December 2026 · BTCUSDm and XAUUSDm · Offline simulation only

**Hold both instruments in research.** The paired strategy lost $121.84 on 1,691 completed virtual trades. Its improvement over 2.29 was $201.45. Gold improved by $305.59 while BTC deteriorated by $104.14. Four of eleven windows finished positive. There is no demonstrated 75% win rate.

## The comparison

| Rules | Trades | Winners | Win rate | Net USD | Max closed drawdown USD | Profit factor |
|---|---:|---:|---:|---:|---:|---:|
|2.27|2,612|1,107|42.38%|−461.00|466.14|0.725|
|2.28|2,629|1,406|53.48%|−492.00|563.99|0.844|
|2.28 retest|2,191|1,166|53.22%|−264.28|316.63|0.896|
|2.29|3,014|1,695|56.24%|−323.29|350.03|0.910|
|2.30|1,691|703|41.57%|−121.84|173.28|0.913|

The first five 2026 windows returned +$41.80. February, May and July independently returned −$89.82. The additional 2025 windows returned −$73.82. The 2.30 rules and source checksum stayed fixed. A separate 2.28 retest is included because there were two sets of entry rules.

| Window UTC | BTC USD | Gold USD | Combined USD |
|---|---:|---:|---:|
|Oct 2025|−4.34|−29.93|−34.27|
|Nov|−9.06|−5.74|−14.80|
|Dec|−22.61|−2.14|−24.75|
|Jan 2026|−11.45|+17.98|+6.53|
|Feb|−27.57|−10.81|−38.38|
|Mar|−8.51|+48.04|+39.53|
|Apr|−16.45|+7.29|−9.16|
|May|−15.12|−41.07|−56.19|
|Jun|−13.59|−4.88|−18.47|
|Jul|−21.88|+26.63|+4.75|
|Aug|−11.17|+34.54|+23.37|
|**Total**|**−161.75**|**+39.91**|**−121.84**|

## What changed and why it matters

- **BTC** uses M1 EMA9 pullbacks with M15 alignment. Strong candles can bypass local resistance. The target is 1.75 ATR or 2.5 ATR for stronger momentum, bounded to 20–120 price units. Trailing starts at 0.8 ATR. BTC lost on 11 of 11 windows, winning 469 of 1,265 trades. On an approximate midpoint basis with the same exits it still lost $69.00 before costs. Timing and direction need work even with a cheaper spread.
- **Gold** uses a closed continuation candle and M15 alignment. The target sits inside 20-bar structure, with an ATR cap and 2–9 price-unit bounds. Trailing starts at 1.2 ATR. Gold won 234 of 426 trades. Its best day accounted for $39.16 of $39.91 net. Ignoring the room check flipped the first five windows from +$102.97 to −$108.12. Even with the check, the three additional 2026 months lost $25.25. Do not increase size.
- **Risk** uses one virtual 0.01 lot ticket per symbol, SL at 1.5 ATR within fixed bounds, individual TP, 15-minute timeout, independent 30-minute pauses after three losses and a shared $300 daily realized loss limit. The limit can be exceeded on open positions. The previous shared three-loss daily lock on identical 2.30 signals produced −$57.19. Faster recovery added 395 trades and worsened net by $64.65. Both lost.
- **Exit labels** include 462 TPs for +$1,099.10, 1,207 SL exits for −$1,226.44 and 22 timeouts for +$5.50. Of the stops, 230 were profitable because the trailing stop moved past entry. An SL label records what closed the trade.
- **Costs** use executable bid and ask plus 10 points round trip per completed trade, then cent rounding. A spread-only replay returned −$116.46. Replacing the 10 points with $0.05 per trade returned −$199.27. The stress changes recovery decisions. The estimated midpoint decomposition in friction.csv fixes exit times and uses the first quote at a matching millisecond. It cannot predict fills.
- **Uncertainty** is large. Resampling 11 whole monthly windows 10,000 times yielded a central 95% range of −$291.55 to +$56.52. Months are assumed exchangeable and this exploratory check cannot establish future profitability.

## Attempts to correct the failures

The scored source was preserved. Experiments below are separate and exploratory.

1. Waiting up to 30 seconds for BTC to improve by a quarter ATR lost money in all three follow-up windows. Requiring actual breakout confirmation or ordinary room improved Q4 2025 BTC from −$36.01 to −$28.28. No strong setup cleared the breakout-only test. No tested BTC variant warrants promotion.
2. One gold observation opened at 21:56 UTC on January 22 and crossed a quote gap. It is unresolved and excluded with subsequent entries for that symbol blocked for the UTC day. The separate guard observer uses the most recent long break in the last 3,000 minute bars to avoid entries in the preceding 16 minutes. It blocked three setups in 2026, including the unresolved one. In Q4 2025 it blocked one loss, moving gold from −$37.81 to −$36.12. Prior breaks cannot predict holidays or schedule changes. This is a safety experiment.
3. Entry delay simulations of 250 ms and one second left 2026 BTC negative and gold positive. They kept bracket distances fixed, skipped entries waiting over five seconds and excluded unresolved trades. Carrying indicators between adjacent months in 2026 reproduced the same net. Adding 42 previously skipped days made 2026 net −$54.94. These checks reuse dates.
4. The observer draws support, resistance, last virtual entry and initial brackets. Blocked observations are tracked separately. audit_log.py checks a future shadow CSV for inconsistent P&L, overlapping entries and missing exits. review.py screens 2026 results per instrument. Neither tool enables orders.

## Data and limits

[Exness public tick history](https://www.exness.com/tick-history/) supplied the 22 monthly symbol archives. The comparison covers 99,510,666 bid/ask ticks on 256 scored calendar days from October 2025 through August 2026. Each window starts on day 8 after seven warm-up days. March ends on day 29 because the BTC archive stopped early. The last 15 minutes are for exits only. Independent historical dates were selected outside earlier evaluation periods. They predate development and are not a prospective walk-forward test. Source hashes are in archives.csv.

All versions use the same offline indicator and quote simulator. 2.27 uses a reconstructed first-signal approximation. Later versions use translated MQL decision logic. Earlier versions use the shared daily lock. full_risks.csv also compares identical policies. Gaps left 2, 0, 0, 2 and 1 unresolved observations respectively in table order. Drawdown uses closed tickets only. Actual execution latency, fees, swaps, platform scheduling, native chart rendering, reconnect behavior and historical calendar restrictions were not reproduced. The gold observer can reject news or unverified calendar data. The active EA was left untouched.

Separate Exness demo historical BTC checks for Aug 17–23, Aug 24–30 and Sep 7–13 returned −$15.10, +$3.47 and −$7.82. August overlaps the public data, so these are excluded. Older demo gold failed coverage. Public and account quotes differ.

## Verification

Both observer builds compiled with zero errors and warnings. 3,250 scalar checks, eight chronological risk scenarios, twelve synthetic log scenarios, 75 ledger reconciliations and 15 dashboard views passed. The expanded replay reproduced 105 files byte for byte. The translated exit logic checked 13,070 complete observations across source files, including blocked ideas, separate demo checks and additional March gold dates omitted from paired scoring. These are not 13,070 filled trades. No bot was launched or deployed and no orders were sent.


## Fresh Exness demo history · December 23, 2026

The observer stayed off. After the terminal became available again, a read-only history check recovered all 255 minutes from 13:00–17:15 UTC, including the previously missing gold tick. The 45,546 BTC ticks and 76,539 gold ticks matched broker M1 volumes and bid OHLC. Entries were eligible until 17:00 UTC, with the final 15 minutes for exits. These prospective quotes are separate from the public totals.

| Version | Virtual trades | Net USD |
|---|---:|---:|
|2.27|4|+6.49|
|2.28|5|−1.38|
|2.28 retest|2|+2.63|
|2.29|5|−3.64|
|2.30|0|0.00|

BTC passed the volatility check on 219 of 240 minutes. Only 22 passed the M15 direction and slope requirements, and none of those passed the M1 trend conditions. The cost ceiling alone would have allowed 230 of 240. Gold had two raw ideas. The room check rejected both. The 13:17 UTC idea would have stopped out for −$2.66 before the extra allowance. The 15:15 idea would have hit TP for +$2.00 before the allowance. No accepted v2.30 TP, SL or overlap could be verified from this window. This small sample gives no evidence that the scalping frequency problem is solved.

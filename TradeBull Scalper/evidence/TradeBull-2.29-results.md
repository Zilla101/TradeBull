# TradeBull 2.29 · Shadow research report
23 December 2026 • BTCUSDm and XAUUSDm • nominal 0.01 lot • USD

**Keep the execution build unchanged.** The new file is a separate, observation-only M1 EA. It has no order API or imports, and cannot trade or manage existing positions. No EA was attached or started. The v2.27 working copy is unchanged. The comparison builds inside original/ and revision/ are research source fixtures, not installation instructions.

## Out-of-sample comparison
These historical windows were not scored in our earlier v2.26–2.28 development replays. They are historical holdouts, not prospective or independently audited results. Some dates were present in the broker archive and available for indicator warm-up. The rules were set before evaluating the comparison. Follow-up sensitivity experiments reused these dates.

Quoted bid/ask, no additional fee, estimated fills. The two tables cover distinct dates and must not be joined as a continuous account.

BTC only • October 17–18, December 7–10 and December 23 10:40–11:45 UTC | Trades | Wins | Net USD | Mean USD | Closed drawdown USD
---|---:|---:|---:|---:|---:
2.27 |80|33|−10.49|−0.1311|10.84
2.28 |84|39|−2.06|−0.0245|7.33
2.28 retest |53|24|−1.33|−0.0251|4.82
2.29 |99|56|+7.56|+0.0764|6.79

December 23 produced no eligible 2.29 BTC shadow signal. Three of six active days lost money. December 9 contributed +$7.45. Omitting that day leaves +$0.11. The $7.56 result is too concentrated to establish a durable advantage.

Paired • December 22, 00:00–07:00 and 09:10–19:30 UTC | BTC USD | Gold USD | Combined USD | Trades | Wins | Closed drawdown USD
---|---:|---:|---:|---:|---:|---:
2.27 |+1.93|−3.81|−1.88|30|19|8.17
2.28 |+1.91|+24.28|+26.19|30|23|3.79
2.28 retest |+1.47|+20.65|+22.12|21|16|3.84
2.29 |+1.25|−11.06|−9.81|26|16|17.41

The paired sample is 17 hours 20 minutes of quotes in two windows, excluding the earlier demo test. There was no shared three-loss lock in these four base-cost paired replays. In the longer BTC sample the lock skipped 284 v2.27 signals and 29 v2.29 signals. This is one reason counts can increase even after stricter filtering.

**Gold economics:** 11 winners averaged $1.00 and seven losses averaged $3.15. With that realized payoff ratio, about 76% wins would have been required just to break even. Seventeen gold exits were stops, including profitable adjusted stops. One expired and none hit TP. The 61.1% observed win rate therefore lost money. It is not a forward probability.

## What changed
- Bitcoin requires a pullback toward EMA9, rising/falling short-term momentum aligned with the closed M15 trend, a directional body and moderate RSI. Gold looks for a rejection beyond a prior 12-minute high or low, then a close inside the range. It rejects a strong opposing trend. These are hypotheses.
- A 10-second quote window, maximum drift of 0.20 ATR, absolute spread cap and 18% ATR friction limit precede acceptance. The remaining room to the opposite range boundary must cover at least 0.55 ATR and three times estimated friction. These thresholds were research decisions. Room to a level is not a forecast.
- Friction is the observed bid/ask spread plus a 10-point round-trip slippage allowance and configurable USD fee per 0.01 lot. The source validates USD price units and contract sizes. Quoted spread is charged once through bid/ask fills. Shadow logs deduct the extra budget once. Default fee is zero, not a claim about Exness pricing.
- Shadow mode records accepted and rejected signals, entry and exit, initial and adjusted stops, target, spread, adverse and favorable excursions, and outcome. It permits overlapping observations so rejected ideas have comparable outcomes. It does not turn all observations into executable trades. Disconnections and gaps longer than a minute invalidate open observations. The chart shows the latest hypothetical levels, estimated costs and decision. The gold calendar can flag observations as unverified. All chart and file behavior still needs native terminal testing.

## What the checks showed
- The same entry set without the new room requirement made $15.98 for BTC alone, compared to $7.56. Removing only the 18% friction cap while keeping absolute spread and room tests produced $7.51. Removing all the new checks produced $17.87. The isolated room test suggests a problem with treating a recent high as a ceiling for a momentum strategy. This is an after-the-fact diagnostic.
- Fixed stops and targets on the original 99 BTC entries produced −$4.13. The original exits produced +$7.56. On the same 18 gold entries, delaying trailing activation from 0.8 to 1.2 ATR improved the result from −$11.06 to −$3.97. It still lost. Matched-entry tests can overlap and are not realizable account paths. Full path reruns are also in sensitivity.csv.
- With the extra 10-point budget applied to every version, 2.29 produced +$7.50 BTC-only and −$10.00 paired. An extra $0.05 per closed ticket changed the daily lock and therefore the selected trades. The resulting totals are not a simple subtraction.
- Older gold tick requests failed. The September 21–October 18 gold sensitivity test uses artificial open-high-low-close and open-low-high-close paths at one quote per second and M1 spread. 2.29 lost $157.05 and $189.45 respectively. These paths are not real fills or evidence about tick ordering. No synthetic data is in either main table.

## Validation and files
The new EA compiled with zero errors and warnings. The Node test includes 824 scalar checks and a static check for order functions. The replay validated tick counts against recorded volume by minute and tested closed-indicator prefixes. The independently translated Finish and Trail rules reproduced all 299 complete real-tick shadow outcomes, including rejected proposals. Comparisons used 1,701,428 actual ticks in seven symbol/windows (see coverage.csv for the authoritative counts). The partial December 23 gold download was excluded. The previously used paired windows, raw EA forward results and historical development data were excluded from the scored samples.

The Python runner approximates 2.27 including intrabar EMA/RSI, and invokes translated scalar MQL rules for the two 2.28 versions and 2.29. No MT5 Strategy Tester, actual broker fills, historical calendar, latency, liquidity, stop/freeze rules, swap, real commissions, margin or full terminal state is emulated. One concurrent position per symbol and three consecutive losses per UTC day are modeled for the trade ledger. The last 15 minutes of each window suppress new trades. Profit is rounded per ticket. The shadow book is separate. Safety checks such as no position increases remain intact.

- summary.csv compares version and fee assumptions. BTC and paired are the main samples. The two alone rows rerun the paired window separately. HL and LH are synthetic gold. ungated is a diagnostic only.
- ledger.csv records model trades, timestamps in UTC milliseconds. MFE and MAE are signed USD excursions from executable prices. shadow.csv includes all candidate outcomes and reasons before concurrency or risk limits. grossUSD includes spread and excludes the extra budget.
- sensitivity.csv separates full sequence reruns from matched entries. audit.csv is the original source inventory. AUDIT.md details the findings.
- Reproduce in a working copy with Python, NumPy and Node. Keep hold229 beside final229. From final229 run node classify.cjs test, python compare229.py, python sensitivity.py and python verify.py. The data bundle is separate. No terminal or account credentials are needed. The classifier translates our own trusted MQL code. Use the unmodified sources to preserve hashes.

## Next decision
Keep gold observation-only. Compare its reversal signals with 2.28 continuations on fresh real quotes, using identical costs and matched entries. For BTC, record both hard range rejection and a shadow alternative which allows trend continuation beyond resistance. Set a fresh evaluation period before looking at results. Require positive net expectancy across more than one period after costs and inspect performance without the best day. Do not unlock larger lots or stacking from these tests.


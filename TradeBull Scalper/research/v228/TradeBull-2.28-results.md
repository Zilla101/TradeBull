# TradeBull 2.28 | Entry research
December 23, 2026 · Exness demo history · BTCUSDm and XAUUSDm · 0.01 lot

**Decision: keep 2.27 as the comparison build.** Neither 2.28 candidate demonstrated a reliable improvement. Neither was deployed. Both use dry-run by default. No instruction to start trading is included.

## Holdout 1 · November 9 through December 6, 2026 UTC
This earlier period had not been scored in prior December 12–20 development runs. M1 and M15 bars were already present for indicator history. All four weekly BTC tick files matched the corresponding broker M1 minutes. Gold ticks for this period could not be retrieved.

BTCUSDm, independent account | 2.27 | 2.28 initial
---|---:|---:
Trades | 394 | 282
Win rate | 48.22% | 48.23%
Net with historical bid/ask | −$10.90 | −$8.07
Mean per trade | −$0.0277 | −$0.0286
Profit factor | 0.91 | 0.91
Net with another $0.05 per ticket | −$28.96 | −$14.89
Weeks outperforming the other version | 3 | 1

In the new rules, 111 breakout entries lost $7.31, 170 continuations lost $0.84 and a single sweep made $0.08. The reduced total loss was accompanied by worse average expectancy.

## Paired tick check · December 11 and December 21 through 21:43 UTC
The exact available minutes were 1,318 and 1,304 for gold. These were outside the previous development replay. BTC and gold shared the three-loss lock. The second session is partial.

Instrument | 2.27 trades | 2.27 net | 2.28 trades | 2.28 net
---|---:|---:|---:|---:
BTCUSDm | 42 | −$2.17 | 12 | −$3.21
XAUUSDm | 16 | +$9.20 | 8 | −$0.94
Combined | 58 | +$7.03 | 20 | −$4.15

Gold had 62.5% winners in both builds. The different dollar results show why average gain relative to average loss matters. This sample is too small for a performance claim.

## Holdout 2 · October 19 through November 8, 2026 UTC
After seeing the first results, a second candidate required a previous close through a 20-bar level, a retest and a close back beyond it. For sweeps it used a 10-bar extreme, a rejection wick and recovery past the previous close. The comparison used three different, earlier weeks that had not been scored. The first candidate and revision are named final228 and retest228. Both use the MT5 version tag 2.28. Do not compare their raw results across periods.

BTCUSDm | 2.27 | 2.28 retest
---|---:|---:
Trades | 261 | 145
Win rate | 48.28% | 45.52%
Net with historical bid/ask | −$15.70 | −$18.95
Average per trade | −$0.0602 | −$0.1307
Profit factor | 0.78 | 0.62

Only four retests and two sweeps executed. The 139 continuation trades lost $17.72. The revised breakout and sweep rules are still under-sampled.

## Gold bar sensitivity only
Exness returned zero older gold ticks on repeated weekly and daily requests. To show uncertainty, two artificial paths traversed each broker M1 candle, open–high–low–close and open–low–high–close, interpolated at one second with the recorded bar spread. These are independent gold simulations and cannot recreate real tick timing. Do not add them to BTC or paired results.

Period and path | 2.27 | 2.28
---|---:|---:
First, high first | −$88.25 | −$77.62
First, low first | −$91.28 | −$144.60
Second, high first | −$46.13 | −$48.44
Second, low first | −$53.18 | −$58.88

## Practical findings
The first candidate uses closed M1 bars, M15 direction, slope, ATR, RSI, an entry quote less than 10 seconds into the next minute, spread at most 20% of ATR and quote drift at most 25% of ATR. Sweeps are inferred from price rejection. The strategy has no order-book evidence that stops were taken. The range for a signal excludes its own bar. The inherited chart score is descriptive and is not a measured win probability.

The one-minute diagnostic for 710 initial BTC signals showed +$0.0423 average mid-price movement and −$0.0221 after crossing the spread. The 3- and 5-minute averages after spread were −$0.0428 and −$0.0594. A smaller target cannot erase the initial cost. Gold’s 47 signals on the two paired dates averaged −$0.5232 after one minute and −$1.14 after three. Diagnostic observations may overlap, ignore position caps and exclude unquoted horizons. They are not filled trades.

For the next experiment, record each signal in shadow mode. Estimate move size versus bid/ask cost by setup, instrument and session on development data. Test only preselected rules on fresh data. Compare mean after-cost P&L, average winner/loss, drawdown and sample size. Keep size and stacking locked. Collect more actual gold ticks before choosing a gold preset.

## Verification and limitations
Both candidates compiled in MetaEditor with zero errors and warnings and each passed 1,371 checks on translated MQL functions with mock platform calls. The offline Python harness invokes the new scalar MQL rules through a JavaScript translation. It reuses the previous Python approximation for 2.27 including early crossover and BTC pullback logic. Closed M15 data and indicator prefix checks are used. SL, TP, trailing and 15-minute timeouts are approximations. No MT5 Strategy Tester, live execution, calendar reconstruction, latency, commissions, swaps, margin checks or terminal state simulation. The optional $0.05 stress changes loss streaks and hence subsequent trade counts. Sessions reset weekly or by paired day. New entries stop in the final 15 minutes. No stacking or increased volume was eligible. Results were not used to modify the baseline.

Folders include ledger.csv (UTC milliseconds), summary.csv, diagnostics.csv, markout.csv and scripts. Window 0 starts November 9. Each integer is a week offset, except 32 and 42 which are December 11 and December 21. Real windows below 32 contain BTC only. HL and LH are artificial gold paths. Results are in USD. Node runs phase1.test.cjs. Python with NumPy runs compare228.py, report.py and markout.py against the existing workspace history and hold228 arrays. Raw broker files remain in the workspace. The checksums pin the tested sources.

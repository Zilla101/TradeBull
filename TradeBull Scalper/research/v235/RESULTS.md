# TradeBull 2.35 | Results

**Keep order execution off.** The strongest observed configuration was the older v2.30 gold strategy alone. The new BTC model reduced losses on the primary reserve. It still lost money in both reserved periods and on validation. The new gold strategy hurt performance. All values below are simulated USD with 0.01 lot per instrument.

## Primary reserved comparison

[Exness public tick history](https://www.exness.com/tick-history/) for BTCUSDm and XAUUSDm, October–December 2024. 32,907,175 quotes after warmup. Training used January–December 2025 and validation used previously researched January–August 2026. These earlier reserved periods are independent historical checks and cannot establish performance on future markets. All monthly windows use days 1–7 for warmup and exclude entries in the last 15 minutes. BTC has two gaps longer than two hours in the primary sample. Open quote gaps over 60 seconds invalidate a path. No unresolved primary or confirmation tickets. One earlier v2.30 gold validation path was incomplete.

| Build | Trades | Win rate | BTC | Gold | Net | Closed drawdown |
|---|---:|---:|---:|---:|---:|---:|
|2.30|116|41.38%|−7.54|+7.06|−0.48|14.63|
|2.34|63|38.10%|−11.52|−3.70|−15.22|18.11|
|2.35|183|45.36%|−0.37|−18.31|−18.68|22.58|

v2.35 monthly net was −$9.85 in October, −$9.53 in November and +$0.70 in December. Its profit factor was 0.689. With spread alone it lost $17.30. Replacing ten points of round-trip allowance with $0.05 and $0.10 per ticket produced −$26.45 and −$35.94. The spread remains included. Changing costs may also affect loss streaks and subsequent eligibility.

The ranking model was trained separately for each symbol on 2,555 BTC and 10,261 gold setups. Predicted net return thresholds at the training 90th percentile were −$0.1513 and −$0.1263. The research build observes high-ranked candidates even with negative estimates. A separate requirement for positive predicted returns produced zero trades in validation and the primary holdout. Never interpret the ranking score as a win probability.

## What changed results

- Ranked BTC with fixed exits lost $10.79. Adaptive exits reduced that loss to $0.37 over 45 trades. Midpoint movement on those entries and exits was +$9.46. Spread and target fill limits consumed $9.84 before allowance and rounding. BTC failed the 50-trade minimum.
- Ranked gold with fixed exits lost $9.40. Adaptive exits lost $18.31 over 138 trades. Here +$5.11 of midpoint movement met $22.11 in spread and target limits before allowance and rounding. The 67 stall exits lost $30.63 and 41 fade exits earned $13.19. A losing exit group cannot simply be removed in hindsight.
- Individually tested, unranked gold sweeps made $1.75 in 21 primary trades but lost $24.64 on validation. The standalone continuation and breakout groups lost money on both symbols. See holdout_experiments.csv for all combinations. Groups use separate occupancy and recovery and are not additive.
- On validation, total v2.30, v2.34 and v2.35 results were −$48.02, −$148.68 and −$241.69. Adaptive exits improved ranked validation totals by $60.42 compared with fixed limits. The 45-second stall boundary was corrected and affected cases were recomputed before scoring any reserved data.

## Secondary test after choosing a pairing

The primary comparison suggested BTC v2.35 with XAU v2.30. After selecting this combination, I reserved an additional July–September 2024 sample with 26,094,894 quotes. This pairing is a separate portfolio experiment, not a replacement for the primary score. It does not send orders.

| Configuration | Validation | Primary | Additional confirmation |
|---|---:|---:|---:|
|v2.30 both|−48.02|−0.48|−3.18|
|v2.34 both|−148.68|−15.22|−0.33|
|v2.35 both|−241.69|−18.68|−22.83|
|BTC 2.35 and gold 2.30|+41.27|+6.69|+3.92|
|Gold 2.30 alone|+77.72|+7.06|+5.34|

The additional pairing had 18 wins in 33 trades and $12.23 closed drawdown. Gold provided 24 trades and +$5.34. BTC contributed nine and −$1.42. With the five-cent allowance the pairing made $2.51 and gold alone made $4.38. Removing the best day left the pairing at −$0.87. An active-day bootstrap using 10,000 draws gives a descriptive central 95% range of −$15.40 to +$23.75 for the pairing. This ignores dependence across days and strategy selection. These results do not support deployment. Gold alone also lost $1.73 on the primary sample after removing its best day.

## Verification

The frozen observation-only MQL source compiled without errors or warnings. Model weights matched, 16 exit cases and eight risk scenarios passed. The primary audit independently recalculated all 2,007 eligible feature vectors, checked selections and matched 183 trades to executable quotes. Both secondary replay ledgers were reconciled. No native terminal execution, forward test or account-specific fee verification was performed. See README for assumptions and reproduction.

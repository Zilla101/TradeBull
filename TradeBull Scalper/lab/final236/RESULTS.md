# TradeBull 2.36 | Results

**Keep order execution off. Stay in Phase 1.** The unused Sep–Nov 2026 holdout did not support any version. The least negative configuration was the unchanged v2.30 gold control alone at −$45.34. BTC reduced results versus gold alone. Do not deploy, do not enable Algo Trading, and do not move to Phase 2.

All results are simulated USD at 0.01 lot per instrument. No orders were sent. Historical v2.21–v2.35 files were preserved. No new MQL file was made because no BTC variant qualified for promotion.

## Fresh holdout, Sep–Nov 2026 (unused)

Exness public tick history for BTCUSDm and XAUUSDm, 26,313,047 quotes after warmup. Days 1–7 warm up; entries stop 15 minutes before month end; day 8 onward only. Archive sizes and SHA256 hashes are in `archives236.csv`. Candidate generation and exit rules are frozen in `protocol.md` and `decision.md` before scoring.

| Configuration | Trades | Win rate | BTC | Gold | Net | Closed DD | PF | Ex-best-day | 95% day bootstrap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|v2.30 both|1213|44.02%|−87.42|−45.34|−132.76|135.73|0.781|−143.97|[−219.15, −47.29]|
|v2.34 both|587|46.68%|−33.17|−5.16|−38.33|64.55|0.870|−49.19|[−98.14, +25.02]|
|v2.35 both|700|45.57%|−42.65|−83.09|−125.74|126.94|0.521|−129.29|[−166.88, −86.84]|
|BTC 2.35 + gold 2.30|559|47.23%|−42.65|−45.34|−87.99|101.60|0.705|−96.04|[−167.03, −12.92]|
|Gold 2.30 alone|94|48.94%|0.00|−45.34|−45.34|59.70|0.762|−54.27|[−121.40, +28.63]|
|v2.36 activity BTC + gold 2.30|186|45.70%|−13.92|−45.34|−59.26|73.71|0.723|−68.19|[−136.12, +16.67]|
|v2.36 activity BTC alone|92|42.39%|−13.92|0.00|−13.92|14.75|0.406|−14.62|[−22.50, −5.55]|

Monthly net, budget fee:

| Configuration | Sep 2026 | Oct 2026 | Nov 2026 |
|---|---:|---:|---:|
|v2.30 both|−13.11|−34.51|−85.14|
|v2.34 both|−49.90|+3.08|+8.49|
|v2.35 both|−41.05|−43.65|−41.04|
|BTC 2.35 + gold 2.30|+4.65|−27.12|−65.52|
|Gold 2.30 alone|+4.25|−9.34|−40.25|
|v2.36 activity BTC + gold 2.30|+3.53|−16.30|−46.49|

Fee stress, net USD (budget = spread plus $0.001 BTC / $0.01 gold allowance, then $0.05 and $0.10 per ticket):

| Configuration | Budget | $0.05 | $0.10 |
|---|---:|---:|---:|
|v2.30 both|−132.76|−193.47|−251.87|
|v2.34 both|−38.33|−66.48|−95.72|
|v2.35 both|−125.74|−158.28|−192.65|
|BTC 2.35 + gold 2.30|−87.99|−114.89|−142.21|
|Gold 2.30 alone|−45.34|−49.10|−53.80|
|v2.36 activity BTC + gold 2.30|−59.26|−67.54|−76.84|
|v2.36 activity BTC alone|−13.92|−18.44|−23.04|

Cost attribution, fresh sample budget:

| Configuration | Trades | Net | Spread cost | Allowance | Before spread/allowance |
|---|---:|---:|---:|---:|---:|
|v2.30 both|1213|−132.76|101.29|2.06|−29.41|
|v2.34 both|587|−38.33|54.02|1.24|+16.93|
|v2.35 both|700|−125.74|89.44|2.81|−33.49|
|BTC 2.35 + gold 2.30|559|−87.99|55.08|1.41|−31.50|
|Gold 2.30 alone|94|−45.34|22.80|0.94|−21.60|
|v2.36 activity BTC + gold 2.30|186|−59.26|29.12|1.03|−29.11|
|v2.36 activity BTC alone|92|−13.92|6.32|0.09|−7.51|

v2.34 had positive pre-cost movement on fresh, but spread and fees turned it negative. BTC v2.35 and the activity candidate were negative before costs.

## Existing historical comparison (net USD, pair, budget)

| Configuration | Validation 2026 Jan–Aug | Primary 2024 Oct–Dec | Confirmation 2024 Jul–Sep |
|---|---:|---:|---:|
|v2.30 both|−48.02|−0.48|−3.18|
|v2.34 both|−148.68|−15.22|−0.33|
|v2.35 both|−241.69|−18.68|−22.83|
|BTC 2.35 + gold 2.30|+41.27|+6.69|+3.92|
|Gold 2.30 alone|+77.72|+7.06|+5.34|
|v2.36 activity BTC + gold 2.30|+74.95|+8.84|+7.82|

The activity candidate beat gold alone on the two 2024 reserves but failed on validation and fresh. It failed the frozen rules: primary 16 BTC trades and confirmation 2 BTC trades are below the 50-trade minimum, it lost on validation, and it lost on fresh. It is a research observation, not a promoted strategy.

## Entry-quality experiments (31 single-factor variants)

Full table: `entry_experiments.csv`, ledger: `entry_ledger.csv`, feature deciles: `feature_diagnostics.csv`.

- Every ranked BTC variant lost money on 2025 training, 2026 validation, and Sep–Nov 2026 fresh. Only one 1-trade breakout variant was +$0.38 on fresh. That is noise.
- Cost and spread filters cut losses but did not make BTC positive. On fresh: cost/ATR ≤ 0.10 gave −$34.23 on 254 trades versus −$42.65 on 465 for v2.35 ranked.
- Momentum filters (M5/M15 trend) did not produce a stable edge. On fresh, M15 ≥ 3.0 gave −$23.71 on 294 trades.
- Liquidity sweeps: ranked sweeps did not reach the frozen model threshold. Unranked sweep lost on training (−$6.09), validation (−$5.95), and fresh (−$1.81). Breakout and continuation lost in every sample.
- The abstain option (skip BTC) beat the BTC pairing in all five samples: training, validation, primary, confirmation, and fresh.
- Open-source ideas reviewed in `research/Stage3_Research_Repo_Findings_20261212.md` were not added. None was independently verified on this quote pipeline. No third-party code was installed or copied.

## Adaptive-exit experiments

Same frozen entry and stop/target rules; one exit factor changed at a time. Full table: `exit_experiments.csv`; reasons: `exit_reasons.csv`.

BTC net USD:

| Sample | Fixed | v2.35 adaptive | Adaptive, no stall | Stall at 60s |
|---|---:|---:|---:|---:|
|Primary 2024 Oct–Dec|−10.79|−0.37|−8.73|−6.04|
|Confirmation 2024 Jul–Sep|−2.75|−1.42|−1.88|−1.87|
|Fresh 2026 Sep–Nov|−32.63|−42.65|−43.29|−38.39|

v2.35 adaptive exits were best on both 2024 reserves, so they stayed frozen. On fresh, removing or delaying the stall exit was slightly less negative than adaptive, but every variant still lost. Fade exits earned and stall exits lost in the adaptive group, but removing stall changed later paths and did not help overall. A losing exit group cannot simply be removed in hindsight.

## Data quality and limits

- Fresh coverage (`coverage236.csv`): BTC 33,118 / 34,550 / 33,119 minutes and 2.74M / 2.87M / 4.45M quotes; gold 23,419 / 23,303 / 21,822 minutes and 5.13M / 4.54M / 6.58M quotes. Gold has weekend breaks over 2 hours (3 / 3 / 4); BTC has none.
- BTC maximum tick gap was 171s, 217s, and 94s in Sep, Oct, Nov. Paths with an open quote gap over 60 seconds are invalidated. No fresh ticket was left unresolved.
- Bootstrap ranges are descriptive and ignore day dependence and strategy selection.
- Offline tests do not cover native MT5 fills, calendar news, disconnects, rollover, broker execution, or account-specific fees. All results are hypothetical.

## Answer to the main question

**BTC does not add after-cost value compared with trading the v2.30 gold control alone.** It detracted in every historical comparison and in the fresh holdout. Its largest problems remain spread and fee drag, weak entry quality, and no repeatable after-cost edge. The machine-learning ranking still has no reliable profitable advantage.

## Verification and reproduction

From the repository root, with Python 3.11/3.12 (NumPy, pandas) and Node.js 18+ on PATH:

```sh
python "TradeBull Scalper/lab/final236/verify236.py"
```

Expected final line: `Offline v2.36 verification passed. No orders.`

Tick archives and converted caches in `lab/hold230` are excluded from Git. To rebuild them: `python final236/fetch236.py`, then run the converters listed in `final236/README.md`. Existing 2024 candidates reproduce the v2.35 raw cache exactly. Replays: `final236/replay-fresh-btc.html` (465 BTC trades) and `final236/replay-fresh-activity.html` (92 trades), with candles, entries, SL, TP, trailing stops and exits.

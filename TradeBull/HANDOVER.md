# TradeBull · Start here for v2.37 (after v2.36)

## v2.36 update

Branch `v2.36` adds the offline v2.36 research folder at [lab/final236](TradeBull%20Scalper/lab/final236). Read [v2.36 results](TradeBull%20Scalper/lab/final236/RESULTS.md), [protocol](TradeBull%20Scalper/lab/final236/protocol.md), [decision](TradeBull%20Scalper/lab/final236/decision.md) and [reproduction](TradeBull%20Scalper/lab/final236/README.md).

- v2.36 tested 31 single-factor BTC entry filters, four exit variants and the abstain option against the frozen v2.30 gold control on existing samples plus unused Exness Sep–Nov 2026 data (26.3M quotes, `archives236.csv`).
- No configuration was profitable on the fresh holdout. Gold v2.30 alone lost $45.34; v2.30 both −$132.76, v2.34 both −$38.33, v2.35 both −$125.74, BTC 2.35 + gold 2.30 −$87.99, activity BTC + gold 2.30 −$59.26, activity BTC alone −$13.92.
- BTC reduced results versus gold alone in every sample. No BTC filter or exit variant met the frozen criteria. Recommendation: abstain from BTC, keep order execution off, stay in Phase 1.
- v2.35 adaptive exits beat fixed, no-stall and 60-second-stall variants on both 2024 reserves. No new MQL or order-capable file was made. Historical v2.21–v2.35 files are unchanged.
- Verify with `python "TradeBull Scalper/lab/final236/verify236.py"`. Replays are in `final236/replay-fresh-btc.html` and `final236/replay-fresh-activity.html`.

Next steps for v2.37: keep the v2.30 gold control unchanged; do not promote BTC without a new, independently verified after-cost edge. Prefer a separately authorized prospective observation window, then native demo checks for execution, latency, news, disconnects and fees. Open-source ideas in research/Stage3 were not incorporated because they were not independently verified on this quote pipeline.

---

## v2.35 handover context (preserved)

Phase 1 is open. Research only on Exness BTCUSDm and XAUUSDm. No live or demo deployment. The current EA at [TradeBullScalper.mq5](TradeBull%20Scalper/TradeBullScalper.mq5) is **v2.27 and capable of sending orders**. The latest [v2.35 shadow source](TradeBull%20Scalper/lab/final235/TradeBullShadow.mq5) observes hypothetical positions. Attaching a demo preset to the older EA can place orders. Leave MT5, Algo Trading, exposure and deployed files untouched.

[Freebuff prompt](FREEBUFF.md) · [Results](TradeBull%20Scalper/lab/RESULTS.md) · [Methods and regeneration](TradeBull%20Scalper/lab/README.md) · [Frozen protocol](TradeBull%20Scalper/lab/final235/protocol.md)

## First check from repository root

Use Python 3.11 or 3.12 with NumPy and pandas, and Node.js 18 or newer on PATH. Run in an isolated environment. No broker credentials or terminal needed.

```sh
python -m pip install numpy pandas
python "TradeBull Scalper/lab/verify_handover.py"
```

This checks the observer hash and model coefficients, 16 exit and eight risk cases, replays, and temporary ledger regeneration from saved candidates. It does not run MT5 or reconstruct raw ticks. Expected final message is “Offline handover verified. No orders.” Keep byte-preserving Git attributes in place for source hashes.

Open the standalone HTML files locally after cloning. [Primary](TradeBull%20Scalper/lab/replay.html) has 183 trades, [confirmation](TradeBull%20Scalper/lab/confirmation.html) 106, [paired confirmation](TradeBull%20Scalper/lab/combined.html) 33 and [validation](TradeBull%20Scalper/lab/validation.html) 1,071. Use Play, market filter and exit filter. Simulated exits use bid for longs and ask for shorts. A profitable SL can occur after trailing.

## Architecture and boundaries

- Work inside `TradeBull Scalper/lab`. The Python Polymarket service in tradebull_bot and Flutter app in tradebull_app do not run the MQL scalper. Avoid changing those projects.
- final230/portfolio.py applies chronological risk, costs and cent rounding. final230/generate.py and final231/run.py are used for the 2.30 baseline. final234/sim.py supplies 2.34. Never overwrite historical builds for a new experiment.
- final235/engine.py builds closed-candle features, first quote at 5–10 seconds and exit paths. model.py implements separate ridge models and ranking. models.json holds frozen coefficients. report.py reconciles ledgers. build.py generates the shadow MQL. hybrid.py and combined.py combine the 2.35 BTC and 2.30 gold ledgers. This is an offline pairing, not an installed EA. The ranking threshold can be negative. Requiring positive scores gave no entries in validation and primary testing.
- The quote-level pipeline uses a sibling hold230 cache. See lab/README.md for archive hashes and commands. The repository includes research inputs, derived candidates, ledgers and replay data. Raw broker archives, credentials, terminal profiles, logs and compiled binaries are intentionally excluded. Older snapshots can rely on earlier cache layouts. Use lab as the canonical reproduction environment.
- The [audit](TradeBull%20Scalper/evidence/TradeBull-2.29-audit.md), [early demo evidence](TradeBull%20Scalper/evidence/TradeBull-forward-test.md) and research/vNNN directories cover the available earlier builds. The demo run established basic execution only. Do not infer native execution from subsequent offline replays.

## Evidence in simulated USD at 0.01 lot

| Variant | Jan–Aug 2026 validation | Oct–Dec 2024 primary | Jul–Sep 2024 confirmation |
|---|---:|---:|---:|
|2.30 both|−48.02|−0.48|−3.18|
|2.34 both|−148.68|−15.22|−0.33|
|2.35 both|−241.69|−18.68|−22.83|
|2.35 BTC and 2.30 gold|+41.27|+6.69|+3.92|
|2.30 gold alone|+77.72|+7.06|+5.34|

The pairing was chosen after seeing the primary results. Its additional test had only 33 trades, $12.23 closed drawdown and −$0.87 excluding the best day. BTC reduced net results in every column. Gold alone also failed the primary best-day check. One 2.30 gold validation path was unresolved. No version cleared the deployment criteria.

## What was tried

| Build | Main lesson |
|---|---|
|2.21–2.24|Risk and execution repairs, demo isolation, stop protection and stress tests. Available snapshots are 2.21, 2.22 and 2.24. No standalone 2.23 snapshot was found.|
|2.25–2.27|Recovery, faster entries, widened sessions and chart analysis. Keep extra positions and scaling disabled.|
|2.28–2.29|Breakouts, liquidity sweeps, continuation, friction gates and shadow observations. No demonstrated edge.|
|2.30–2.32|Gold baseline, selective momentum and Fibonacci/previous-day levels. 2.31 and 2.32 failed to beat the combined 2.30 baseline on reserved dates.|
|2.33|Donchian and EMA rules. Removing BTC activity gating increased historical losses from $58.70 to $472.66.|
|2.34|Reclaims, rejection candles and longer gold exits. Fewer timeouts shifted losses into stops. Uncapped BTC exits worsened results.|
|2.35|M5/M15 trend, M1 liquidity patterns, tick confirmation, ML ranking and adaptive exits. Adaptive exits helped BTC on the primary reserve but hurt gold. Stall exits were expensive. BTC never demonstrated a repeatable after-cost edge.|

## Proposed next experiment

1. Create a v2.36 branch and a separate lab/final236 folder. Preserve frozen files. Record the exact Git base, test assumptions, hashes and sample split before scoring.
2. Keep v2.30 gold unchanged as a control, evaluate gold alone versus the paired approach, and keep BTC in research. Measure each trade’s spread relative to its stop, executable forward returns and time-to-exit. Include an abstain option. Treat any new filter as an experiment and change one factor at a time.
3. All July 2024–August 2026 public windows have been used. Some later 2026 MT5 windows were also studied in earlier work. Check overlapping timestamps and archive provenance before claiming fresh evidence. A new prospective observation window is preferable when separately authorized. Never train on the evaluation sample.
4. Use the same bid/ask, 0.01 lot, one position per symbol, three-loss recovery, daily cap, delay, gap and cost rules. Compare with v2.30, v2.34, v2.35, the fixed pairing and gold only. Report per symbol, month, exit, net, drawdown, profit factor, fees, missing data and best-day sensitivity. Include replays, raw-to-ledger checks and reproducible commands.
5. Carry forward the existing research criteria of at least 50 completed trades per evaluated market per split, positive after costs on validation and independent data, at $0.05 stress and without the best day. These are minimum research checks. Native compilation, order protection, latency, news, disconnects, rollover, overlap and broker execution remain separate demo checks. Stay in Phase 1 and report failures honestly.

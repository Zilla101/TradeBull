# TradeBull 2.34 | Research only

Open replay.html for January–March 2025 or regression.html for the 17 previously used monthly windows. Choose a symbol and press Play. The line before entry shows the prior range boundary for BTC or final EMA value for gold. Prices after entry are executable exit quotes sampled around once per second with stop moves and simulated final fills included. Simulation evaluates each archived tick. No broker connection or order execution.

## Reproduction
From the extracted root, install Python with numpy and pandas and use Node.js on PATH. Run the following offline checks using bundled candidate data.

```
node final234/test.cjs
python final230/test_policy.py
python final234/report.py holdout prior01 prior02 prior03
node final234/check_view.cjs replay.html
node final234/check_view.cjs regression.html
```

The optional full run requires multi-gigabyte working space. Use the following commands in order, verifying the six downloaded archives against final234/archives.csv before conversion. The pipeline waits for expected archives. It runs the legacy 2.30 generator, which also computes unused v2.31 rows, then the original v2.33 build and frozen v2.34 build. Do not attach historical test source files to a terminal.

```
python final234/fetch.py
python final234/pipeline234.py
python final234/audit.py prior01 prior02 prior03
python final234/quality.py prior01 prior02 prior03
python final234/paired.py holdout prior01 prior02 prior03
python final234/sensitivity.py holdout prior01 prior02 prior03
python final234/diagnose.py holdout
python final234/view.py holdout prior01 prior02 prior03
```

Re-score the older windows with python final234/report.py regression prior04 prior05 prior06 prior07 prior08 prior09 prior10 prior11 prior12 public01 public02 public03 public04 public05 public06 public07 public08. Rebuilding the older replay requires the original local feed caches. Raw archive files are excluded. Generated sources are included directly. create.py and enhance.py document how they were assembled in the original workspace, and are unnecessary for running these checks.

## Interpretation
All builds use virtual 0.01 lot per instrument, one active ticket per instrument, concurrent symbols allowed, thirty minutes of recovery after three losses and the same daily cap. Spread is implicit in bid/ask. Default additional costs are ten points per round trip. The stress checks replace that allowance. Ledger values are cents. Drawdown uses closed trades. Long quote gaps invalidate active paths. Native chart rendering, MT5 fills, news calendar, latencies and actual broker charges have not been validated. Earlier windows have known data gaps. Historical performance cannot establish future returns.

Gold paired results freeze the original accepted entries and vary exit timing. Sensitivity results replay all gated gold candidates with updated occupancy and recovery after earlier closes. The 30-second variant was chosen after looking at older returns and stays exploratory. The 420-second limit is the frozen v2.34 rule. No tuning on Q1 results.

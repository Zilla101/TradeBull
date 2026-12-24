# TradeBull 2.30 · Offline research

Open dashboard.html locally or read RESULTS.md. The paired results are full_pooled.csv and full_months.csv. full_risks.csv varies costs and loss rules. trades.csv also includes three older demo BTC slices, which are excluded from all public totals. The prefix all_ means Jan–Aug 2026, prior_ means Oct–Dec 2025, confirm_ means February, May and July 2026. Unprefixed pooled.csv covers the first five 2026 windows. For candidate tables use mode normal and the portfolio ledger to identify accepted tickets. A raw candidate is not a fill.

TradeBullShadow.mq5 is the scored observer. The guard subfolder is a separate experiment. The prior folder contains older MQL sources solely as inputs to the offline translations. Some older files contain trading code. Never attach these fixtures to a terminal. No executable installation is needed for analysis.

## Recheck the packaged results

Use Python 3.11+ with NumPy and pandas, and a modern Node.js runtime. Keep file bytes unchanged for source checksum verification. From the package root run the following offline commands.

```
cd final230
node test.cjs
python test_policy.py
python test_log.py
python review.py
python full.py
python validate.py prior10 prior11 prior12 public01 public03 public04 public06 public08 aug2 aug3 sep1 public02 public05 public07
node check_dashboard.cjs
```

## Regenerate from archives

The public inputs are not bundled. Run these commands from the package root with network access for the first three scripts. Check file hashes against archives.csv before replacing any results. Use a separate copy. The demo quote files are local to the original workspace under work/hold230. For the public-only run omit the three demo tags from the portfolio ledger. The original rebuild230.py uses hard links in an isolated sibling directory and expects the original local demo inputs too.

```
python public230.py 01 02 03 04 05 06 07 08
python btc2025.py 10 11 12
python gold2025.py 10 11 12
cd final230
python convert.py 01 02 03 04 05 06 07 08
python convert2025.py 10 11 12
python gold2025.py 10 11 12
python generate.py prior10 prior11 prior12 public01 public02 public03 public04 public05 public06 public07 public08
python portfolio.py prior10 prior11 prior12 public01 public03 public04 public06 public08 public02 public05 public07
python diagnose.py
python attribution.py
python confirm.py
python prior_test.py
python full.py
python isolate.py
python continuous.py
python touch.py public01 public03 public06
python breakout.py
python session_check.py
python friction.py
python verify.py prior10 prior11 prior12 public01 public02 public03 public04 public05 public06 public07 public08
python dashboard.py
```

The MQL observer requires real platform services for chart, timer, state and calendar checks. Those were not run. No credentials, terminal control scripts or account identifiers are required for this package.


The final ledger also includes fresh255 for the separate December demo replay. See fresh_BTC.csv and RESULTS.md. The 105-file reproducibility comparison preceded this addendum. The public totals exclude all demo windows. To update the combined ledger locally, include fresh255 in the portfolio arguments after the other tags. The full 2025–26 archive check and the December demo check are distinct.

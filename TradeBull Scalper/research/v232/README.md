# TradeBull shadow research 2.32

Read RESULTS.md and open dashboard.html. No setup in MetaTrader is needed. The top-level observer in final232 is the scored version. TradeBullGuard is the separate session experiment. Older MQL sources in final230/prior are research fixtures that can contain order code. Never deploy those fixtures.

The package omits raw archives. For an offline recheck using Python with NumPy and a current Node.js runtime, run from final232.

```
node test.cjs
python compare.py holdout prior07 prior08 prior09
python cut.py prior07 prior08 prior09
python validate.py holdout regression cut
python dashboard.py
node check_dashboard.cjs
```

To reconstruct the reserved test from public data, use a fresh copy, add pandas and run from package root. Only the first two scripts need network access. Check archive hashes in final232/archives.csv before conversion. Keep source bytes intact for checksum checks.

```
python btc2025.py 07 08 09
python gold2025.py 07 08 09
python final230/convert2025.py 07 08 09
python final230/gold2025.py 07 08 09
python final231/run.py holdout prior07 prior08 prior09
python final232/replay232.py prior07 prior08 prior09
python final232/compare.py holdout prior07 prior08 prior09
python final232/cut.py prior07 prior08 prior09
python final232/guard.py holdout prior07 prior08 prior09
python final232/targets.py holdout prior07 prior08 prior09
```

The 232 candidate tables include control rows labelled outside. Only rows listed in the corresponding ledger are counted as filled tickets. Ledger P&L is in cents. Summary tables are in USD. Standard cost allowance is budget. Unresolved events have no P&L. The regression tag sequence for compare.py is prior10 prior11 prior12 public01 public02 public03 public04 public05 public06 public07 public08.


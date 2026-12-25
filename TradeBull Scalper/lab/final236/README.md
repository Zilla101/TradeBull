# TradeBull 2.36 | Offline research

Research only. No MT5 connection, no Algo Trading, no orders. Read `RESULTS.md` first, then `protocol.md` and `decision.md`.

## What is here

- `protocol.md`: frozen split and rules, including the unused Sep–Nov 2026 holdout.
- `decision.md`: pre-holdout decision written before opening fresh months.
- `engine236.py`: v2.35 candidate rules plus four exit variants (`fixed`, `adapt`, `trad`, `stall60`). Reproduces v2.35 `fixed`/`adapt` outcomes exactly on 2024 quotes.
- `baseline230.py`, `baseline234.py`: frozen v2.30 and v2.34 reproduction that writes only under `final236/base230` and `final236/base234`.
- `experiments.py`: 31 single-factor entry experiments, feature deciles and exit diagnostics.
- `exits.py`: exit-variant experiments on primary, confirmation and fresh samples.
- `evaluate236.py`: comparison of v2.30, v2.34, v2.35, pairing, gold-only and v2.36 activity candidate.
- `verify236.py`: offline checks (frozen source, exit cases, risk scenarios, 2024 reproduction, fresh ledgers, replays).
- `replay-fresh-btc.html`, `replay-fresh-activity.html`: interactive replays with candles, entries, SL, TP, trailing stops and exits.
- CSV outputs: `entry_experiments.csv`, `entry_ledger.csv`, `feature_diagnostics.csv`, `exit_experiments.csv`, `exit_reasons.csv`, `comparison236.csv`, `comparison236_months.csv`, `comparison236_ledger.csv`, `coverage236.csv`, `archives236.csv`.

## Fresh data

Tags `fresh09`, `fresh10`, `fresh11` are Exness public 2026 Sep, Oct, Nov archives. Sizes and SHA256 hashes are in `archives236.csv`. Raw tick zips and `.npz` caches in `lab/hold230` are excluded from Git.

## Data and generated files in Git

Raw tick zips and `.npz` caches in `lab/hold230` are excluded from Git. Generated ledgers, per-return CSVs, candidate JSON caches, labeled trade CSVs and `entry_experiments.csv` are stored with the v2.37 handover commit. Replay HTML files are rebuilt by `view236.py`. The eight summary result tables are in Git, including `comparison236.csv`.

## Rebuild commands

Run from `TradeBull Scalper/lab` with Python (NumPy, pandas) and Node.js. Use a virtual environment.

```sh
python final236/fetch236.py
python final235/convert2024.py 07 08 09 10 11 12
python final235/gold2024.py 07 08 09 10 11 12
python final236/convert236.py
python final236/engine236.py blind07 blind08 blind09 blind10 blind11 blind12 fresh09 fresh10 fresh11
python final236/baseline230.py fresh09 fresh10 fresh11
python final236/baseline234.py fresh09 fresh10 fresh11
python final236/experiments.py
python final236/exits.py
python final236/evaluate236.py
python final236/verify236.py
```

Rebuild replays with `view236.py` (or the calls in `verify`/RESULTS). The default `if __name__ == '__main__'` call builds the BTC v2.35 ranked replay; the activity replay uses `pred=lambda q: q['x'][7] >= 1.0`.

## Result summary

No version was profitable on the unused fresh holdout. Gold v2.30 alone lost $45.34, less than every other configuration. BTC reduced results versus gold alone. Keep order execution off and stay in Phase 1.

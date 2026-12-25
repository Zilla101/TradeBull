# TradeBull 2.37 | Offline research

Research only. No MT5 connection, no Algo Trading, no orders. Read `RESULTS237.md` first, then `protocol.md`.

## What is here

- `protocol.md`: frozen v2.37 design, 16 exit variants, data split and pass rule.
- `engine237.py`: offline runner for the BTC exit time and target test. It reuses the frozen v2.36 entry, model, stop, trailing, fade, 45s stall, cost and portfolio rules. It writes only under `final237/`.
- `RESULTS237.md`: partial old-data results and gate status.
- `sample_summary237.csv`: sample-level metrics and fee stress.
- `exit_experiments237.csv`: per-month metrics by variant and fee/scope.
- `monthly237.csv`: month net by sample and variant.
- `exit_reasons237.csv`: exit reasons by sample, variant and month.
- `ledger237.csv`: every simulated BTC candidate row.
- `run237.log`: console output.

## Current status

Only the old 2024 reserves ran: primary `blind10–blind12` and confirmation `blind07–blind09`. No variant passes the frozen pass rule. Training (`prior03, prior06–prior12`) and validation (`public01–public08`) need BTC quote caches that are not in this repository; the frozen protocol says no new download. Fresh holdout `fresh09–fresh11` stayed sealed. No promotion.

## How to run

From `TradeBull Scalper/lab`, with Python (NumPy, pandas) and the sibling `hold230` quote cache present:

```sh
python final237/engine237.py
```

The runner refuses missing quote caches and only scores the old tags listed above.

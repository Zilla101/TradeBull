# TradeBull · Start here for v2.37 (handover to Antigravity)

Phase 1 is open. Research only on Exness BTCUSDm and XAUUSDm. No live or demo deployment. The current EA at [TradeBullScalper.mq5](TradeBull%20Scalper/TradeBullScalper.mq5) is **v2.27 and capable of sending orders**. The latest [v2.35 shadow source](TradeBull%20Scalper/lab/final235/TradeBullShadow.mq5) observes hypothetical positions. Attaching a demo preset to the older EA can place orders. Leave MT5, Algo Trading, exposure and deployed files untouched.

[Antigravity prompt](ANTIGRAVITY.md) · [v2.37 results](TradeBull%20Scalper/lab/final237/RESULTS237.md) · [v2.36 results](TradeBull%20Scalper/lab/final236/RESULTS.md) · [Methods and regeneration](TradeBull%20Scalper/lab/README.md) · [v2.37 protocol](TradeBull%20Scalper/lab/final237/protocol.md)

Base branch: `v2.36`. Work inside `TradeBull Scalper/lab`. Copy new outputs only into the current folder (`final237/`). Never overwrite historical folders for a new experiment. Do not commit, push, merge, deploy or enable Algo Trading without Darell's approval. **Do not download new data without Darell's approval.** The v2.37 protocol freezes "no new download".

## First check from repository root

Use Python 3.11 or 3.12 with NumPy and pandas, and Node.js 18 or newer on PATH. Run in an isolated environment. No broker credentials or terminal needed.

```sh
python -m pip install numpy pandas
python "TradeBull Scalper/lab/final236/verify236.py"
```

Expected final message: `Offline v2.36 verification passed. No orders.` This checks v2.36 (observer hash, model coefficients, exit/risk cases, replay HTML if present, ledger regeneration). It does not run v2.37, MT5 or raw ticks.

The check needs the sibling `lab/hold230` quote cache for the fresh tags (`.npz` files, 2.6 GB, excluded from Git). The local handover working copy includes it. On a fresh clone without that cache, the check stops at the fresh cache step; ask Darell for the cache, or rebuild it with `python final236/fetch236.py` and the converters in `final236/README.md`. The v2.37 runner also needs that cache for the 2024 reserves.

## Where the work stands | v2.37 old-data run is partial

- v2.37 protocol `final237/protocol.md` is frozen: 4 target levels (T15/T20/T25/T30) × 4 hard time limits (90/180/300/600s) = 16 BTC exit variants. Only take-profit target and time limit change. Entry, model weights, stop, trailing, fade, 45s stall, costs and portfolio rules are exactly v2.36.
- Gold v2.30 is the unchanged control. Never refit `final235/models.json`.
- Ran all 16 variants on the old 2024 reserves only:
  - Primary `blind10–blind12` (Oct–Dec 2024): base `T15_90` −$0.37 on 45 BTC trades; best `T30_180` +$2.80, but ex-best-day −$0.47; 45 trades is below the 50-trade minimum.
  - Confirmation `blind07–blind09` (Jul–Sep 2024): base −$1.42 on 9 trades; every variant negative.
  - Gold v2.30 control reproduced exactly: primary +$7.06 (42 trades), confirmation +$5.34 (24 trades).
  - No variant passes the frozen rule. Counts are 45 and 9 (< 50), every ex-best-day is negative, confirmation is negative for all. Gold beat every BTC variant in both reserves.
  - Why 180s/300s/600s are identical: the 45s stall and fade exits end trades before 180s, so longer limits never bind.
- Not run yet: training `prior03, prior06–prior12` (2025) and validation `public01–public08` (2026 Jan–Aug). BTC quote `.npz` caches/archives are missing locally for those months; only `final235` candidate JSON rows exist, which cannot score new exits. I stopped because the protocol forbids new downloads.
- Fresh holdout `fresh09–fresh11` (Sep–Nov 2026) stays **SEALED**. Do not open, read or score it until Darell gives separate approval.
- No promotion. BTC stays research only. Keep order execution off. Stay in Phase 1. If Darell approves the fetch, download old BTC archives for `prior03, prior06–prior12, public01–public08` (Exness tick archive URL pattern in `final236/fetch236.py`), convert to `.npz`, reuse or rebuild the candidate cache, then score all 16 variants with `python final237/engine237.py`. Do not change the frozen pass rule after seeing results.

## v2.37 partial result, BTC alone, budget cost

| Variant | Primary trades | Primary net | Primary ex-best day | Primary $0.05 stress | Confirmation trades | Confirmation net | Confirmation ex-best day | Confirmation $0.05 stress |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T15_90 (v2.36 base) | 45 | −0.37 | −2.53 | −2.62 | 9 | −1.42 | −3.22 | −1.87 |
| T15_180/300/600 | 45 | +0.09 | −2.50 | −2.15 | 9 | −1.42 | −3.22 | −1.87 |
| T20_90 | 45 | −0.44 | −2.51 | −2.69 | 9 | −0.82 | −3.22 | −1.27 |
| T20_180/300/600 | 45 | +0.62 | −2.57 | −1.62 | 9 | −0.82 | −3.22 | −1.27 |
| T25_90 | 45 | +0.76 | −1.91 | −1.49 | 9 | −0.22 | −3.22 | −0.67 |
| T25_180/300/600 | 45 | +2.42 | −1.37 | +0.18 | 9 | −0.22 | −3.22 | −0.67 |
| T30_90 | 45 | +1.96 | −1.31 | −0.29 | 9 | −1.13 | −3.22 | −1.58 |
| T30_180/300/600 | 45 | +2.80 | −0.47 | +0.56 | 9 | −1.13 | −3.22 | −1.58 |
| Gold v2.30 control | 42 | +7.06 | −1.73 | — | 24 | +5.34 | +0.55 | — |

Full table, monthly, exit reasons, ledger and log are in `final237/`. Pair (BTC + gold) nets are in `sample_summary237.csv`.

## Frozen pass rule for v2.37 (from `final237/protocol.md`)

A BTC variant is acceptable only if all are true after budget cost:

1. At least 50 completed trades in every one of the four old samples (training, validation, primary, confirmation).
2. Positive net in all four samples.
3. Positive net after removing the best day in all four samples.
4. Positive net at the $0.05 fee stress in primary, confirmation and validation.

Only a variant that passes all four may go to a fresh holdout check, and that check needs separate approval from Darell. If none passes, no promotion.

## Architecture and boundaries

- The Python Polymarket service in `tradebull_bot` and Flutter app in `tradebull_app` do not run the MQL scalper. Avoid changing those projects.
- `final230/portfolio.py` applies chronological risk, costs and cent rounding. `final230/generate.py` and `final231/run.py` are used for the 2.30 baseline. `final234/sim.py` supplies 2.34. Never overwrite historical builds for a new experiment.
- `final235/engine.py` builds closed-candle features, first quote at 5–10 seconds and exit paths. `model.py` implements separate ridge models and ranking. `models.json` holds frozen coefficients. `report.py` reconciles ledgers. `build.py` generates the shadow MQL. `hybrid.py` and `combined.py` combine the 2.35 BTC and 2.30 gold ledgers. This is an offline pairing, not an installed EA. The ranking threshold can be negative. Requiring positive scores gave no entries in validation and primary testing.
- `final236/` is the completed v2.36 research (entry experiments, exit experiments, fresh evaluation, labels, replays). `model236.py` has `read_cand` and `extra_gold`; `common.py` has `ranked`, `policy`, `stats`.
- `final237/engine237.py` is the offline v2.37 runner and exit walker. It writes only under `final237/`. Base `T15_90` reproduces cached v2.36 adaptive outcomes exactly on 2024 quotes.
- The quote-level pipeline uses a sibling `hold230` cache. See `lab/README.md` for archive hashes and commands. Raw broker archives, credentials, terminal profiles, logs and compiled binaries are intentionally excluded. Use `lab` as the canonical reproduction environment.
- The [audit](TradeBull%20Scalper/evidence/TradeBull-2.29-audit.md), [early demo evidence](TradeBull%20Scalper/evidence/TradeBull-forward-test.md) and `research/vNNN` directories cover earlier builds. The demo run established basic execution only. Do not infer native execution from offline replays.

## Evidence in simulated USD at 0.01 lot

Fresh holdout Sep–Nov 2026 (v2.36, unused):

| Configuration | Trades | Net | Closed DD | PF | Ex-best-day |
|---|---:|---:|---:|---:|---:|
| v2.30 both | 1213 | −132.76 | 135.73 | 0.781 | −143.97 |
| v2.34 both | 587 | −38.33 | 64.55 | 0.870 | −49.19 |
| v2.35 both | 700 | −125.74 | 126.94 | 0.521 | −129.29 |
| BTC 2.35 + gold 2.30 | 559 | −87.99 | 101.60 | 0.705 | −96.04 |
| Gold 2.30 alone (control) | 94 | −45.34 | 59.70 | 0.762 | −54.27 |
| v2.36 activity BTC + gold 2.30 | 186 | −59.26 | 73.71 | 0.723 | −68.19 |
| v2.36 activity BTC alone | 92 | −13.92 | 14.75 | 0.406 | −14.62 |

Historical, pair, net USD budget cost (v2.36):

| Configuration | Validation 2026 Jan–Aug | Primary 2024 Oct–Dec | Confirmation 2024 Jul–Sep |
|---|---:|---:|---:|
| v2.30 both | −48.02 | −0.48 | −3.18 |
| v2.34 both | −148.68 | −15.22 | −0.33 |
| v2.35 both | −241.69 | −18.68 | −22.83 |
| BTC 2.35 + gold 2.30 | +41.27 | +6.69 | +3.92 |
| Gold 2.30 alone | +77.72 | +7.06 | +5.34 |
| v2.36 activity BTC + gold 2.30 | +74.95 | +8.84 | +7.82 |

No version cleared the deployment criteria. BTC reduced net results versus gold alone in every fresh comparison and in all three historical pair comparisons. The activity candidate failed validation and fresh. One 2.30 gold validation path was unresolved. Keep order execution off.

## What was tried

| Build | Main lesson |
|---|---|
| 2.21–2.24 | Risk and execution repairs, demo isolation, stop protection and stress tests. Available snapshots are 2.21, 2.22 and 2.24. No standalone 2.23 snapshot was found. |
| 2.25–2.27 | Recovery, faster entries, widened sessions and chart analysis. Keep extra positions and scaling disabled. |
| 2.28–2.29 | Breakouts, liquidity sweeps, continuation, friction gates and shadow observations. No demonstrated edge. |
| 2.30–2.32 | Gold baseline, selective momentum and Fibonacci/previous-day levels. 2.31 and 2.32 failed to beat the combined 2.30 baseline on reserved dates. |
| 2.33 | Donchian and EMA rules. Removing BTC activity gating increased historical losses from $58.70 to $472.66. |
| 2.34 | Reclaims, rejection candles and longer gold exits. Fewer timeouts shifted losses into stops. Uncapped BTC exits worsened results. |
| 2.35 | M5/M15 trend, M1 liquidity patterns, tick confirmation, ML ranking and adaptive exits. Adaptive exits helped BTC on the primary reserve but hurt gold. Stall exits were expensive. BTC never demonstrated a repeatable after-cost edge. |
| 2.36 | 31 entry ideas, exit experiments and the unused Sep–Nov 2026 holdout. Every ranked BTC variant lost on training, validation and fresh. The abstain option (skip BTC) beat the pairing in all five samples. Gold 2.30 alone was least negative on fresh (−$45.34). |
| 2.37 | BTC exit time/target test on old data. Only 2024 primary/confirmation scored so far. Raising target helped primary but confirmation stayed negative; every variant fails the frozen rule on available data. Long time limits (180s+) are inert while 45s stall and fade remain frozen. |

## Next steps for Antigravity

1. Read this file, `final237/protocol.md`, `final237/RESULTS237.md` and `final236/RESULTS.md` before changing anything. Verify the v2.36 baseline with the command above and report any mismatch.
2. Ask Darell for a separate decision on the missing old BTC quote data (`prior03, prior06–prior12, public01–public08`). Do not fetch without his approval. If approved, build the caches, run all 16 frozen v2.37 variants on training and validation, and write outputs only under `final237/`.
3. Apply the frozen pass rule exactly as written. Do not add variants or change the rule after seeing results. Do not hand-edit result tables.
4. If a variant passes all four old samples, ask Darell separately before opening `fresh09–fresh11`. If none passes, report it, keep BTC research only, keep gold v2.30 as control, and stay in Phase 1.
5. Keep the same data and cost rules: Exness bid/ask, 0.01 lot, one position per symbol, three-loss recovery, daily closed-loss cap, 60s gap invalidation, cent rounding, $0.05 and $0.10 fee stress. Report per symbol, month, exit, net, drawdown, profit factor, fees, missing data and best-day sensitivity. Include raw-to-ledger checks and reproducible commands.
6. Never train on the evaluation sample. Never refit `final235/models.json`. Never deploy, enable Algo Trading or increase exposure.

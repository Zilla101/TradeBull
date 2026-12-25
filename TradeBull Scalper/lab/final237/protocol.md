# v2.37 protocol (DRAFT, frozen before run) | BTC exit time and target test

Status: DRAFT for approval. Not run. Date: 2026-12-25.
Research only. No MT5 connection, no Algo Trading, no orders. Stay in Phase 1.
Base: branch `v2.36` at commit `623cfaf`. Historical files stay unchanged.

## Question

Can a change to BTC exit time limit and profit target alone turn BTC v2.35 ranked entries net positive after cost on old data? Keep the BTC entry and the v2.30 gold control unchanged.

## Scope: what changes and what does not

Only two exit parameters change: the hard time limit and the take profit target.

All of these stay exactly as in v2.36:

- BTC entry: v2.35 ranked BTC candidate rules, frozen model weights and thresholds in `final235/models.json`, cost gate `spread > 30` or `cost > 0.22 * a` or `cost > 0.25 * limit`, setup, direction, session guard. Never refit.
- Stop loss: `-min(110, max(15, 1.1 * a))` price points.
- Trailing stop: starts at gain `>= 0.80 * a`, then moves to `max(stop, extra + 0.03 * a, gain - 0.65 * a)`. `extra = 0.10` for BTC.
- Fade exit: after 15 seconds, when best gain `>= 0.40 * a` and gain falls to `55%` of best gain or less.
- Stall exit: at 45 seconds, when best gain `< 0.20 * a`.
- Lot size 0.01 per trade, no increase, no martingale.
- Portfolio rules from `final230/portfolio.py`: one position per symbol, 30-minute recovery after three losses, daily closed-loss cap, 60-second gap invalidation, bid/ask execution, cent rounding.
- Cost model: spread plus $0.001 BTC allowance per ticket, with $0.05 and $0.10 fee stress. All unresolved paths stay excluded.

`a` is the same ATR as v2.36: mean true range of the last 14 completed one-minute bars at the signal bar.

## Data split

Old data only. No new download. No refit. No fresh month.

| Sample | Tags | Months | Role |
|---|---|---|---|
| Training | prior03, prior06-prior12 | 2025 (8 cached months) | Old training data |
| Validation | public01-public08 | 2026 Jan-Aug | Old validation data |
| Primary reserve | blind10-blind12 | 2024 Oct-Dec | Old primary data |
| Confirmation reserve | blind07-blind09 | 2024 Jul-Sep | Old confirmation data |
| Fresh holdout | fresh09-fresh11 | 2026 Sep-Nov | SEALED. Do not open, read or score until separate approval |

The four old samples cover all 22 windows used in v2.36 entry experiments. Training months prior01, prior02, prior04 and prior05 have no cached score file, so they stay unscored. Do not rebuild or refit them for this test.

## Frozen variant grid

Four target levels times four time limits. Freeze all 16 before the run. No extra variant, no combination, no change after seeing results.

Target = min(cap, multiplier * a). Time limit is the hard exit age.

| ID | Target multiplier | Target cap (price points) | Time limit |
|---|---:|---:|---:|
| T15_90 | 1.5 | 180 | 90 s (v2.36 base) |
| T15_180 | 1.5 | 180 | 180 s |
| T15_300 | 1.5 | 180 | 300 s |
| T15_600 | 1.5 | 180 | 600 s |
| T20_90 | 2.0 | 240 | 90 s |
| T20_180 | 2.0 | 240 | 180 s |
| T20_300 | 2.0 | 240 | 300 s |
| T20_600 | 2.0 | 240 | 600 s |
| T25_90 | 2.5 | 300 | 90 s |
| T25_180 | 2.5 | 300 | 180 s |
| T25_300 | 2.5 | 300 | 300 s |
| T25_600 | 2.5 | 300 | 600 s |
| T30_90 | 3.0 | 360 | 90 s |
| T30_180 | 3.0 | 360 | 180 s |
| T30_300 | 3.0 | 360 | 300 s |
| T30_600 | 3.0 | 360 | 600 s |

Stall, fade, stop, trailing stop and entry do not change in any variant. `T15_90` is the frozen v2.36 BTC control.

## Control

Gold v2.30 stays the unchanged control. Same old samples, same cost model, same portfolio rules. No gold rule changes. Compare each BTC variant alone and BTC plus gold control against gold control alone. Gold result must match the existing v2.36 numbers on the same windows.

## Metrics to report

For every variant, per sample and per month: trades, wins, win rate, net USD, mean, profit factor, closed drawdown, ex-best-day net, active days, positive days, cost sum (spread and fee), net before cost, and exits by reason (TP, SL, fade, stall, time, gap). Show all 16 variants, including losses. Bootstrap ranges are descriptive only.

## Frozen pass rule

A BTC variant is acceptable only if all of these are true after budget cost:

1. At least 50 completed trades in every one of the four old samples.
2. Positive net in training, validation, primary and confirmation.
3. Positive net after removing the best day in each of the four samples.
4. Positive net at the $0.05 fee stress in primary, confirmation and validation.

Only a variant that passes all four may go to a fresh holdout check. That check needs separate approval from Darell. If no variant passes, no promotion. BTC stays research only. Do not open the fresh holdout.

## Decision and limits

- No deployment. No order execution. Stay in Phase 1.
- No hand editing of result tables. Write new outputs only under `lab/final237/`.
- Do not call any result profitable before it passes the frozen rule.
- Report all failures honestly, including variants that lose more than the base.

## Approval gate

Nothing in this protocol may run until Darell gives approval. Approval of this draft only allows the code and the old-data run; it does not allow the fresh holdout.

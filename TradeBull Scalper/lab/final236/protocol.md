# v2.36 frozen research protocol

Git base: branch `v2.36` from commit `21b7158` (main). Research only; no orders, no Algo Trading, no MT5 connection.

## Question

Does BTC v2.35 (or any single-factor BTC improvement) add after-cost value beside the frozen v2.30 gold control? Keep the gold control unchanged. Never increase lot sizes. Stay at 0.01 lot, one position per symbol, 30-minute recovery after three losses, daily closed-loss cap, 60-second gap invalidation, bid/ask execution and cent rounding from `final230/portfolio.py`.

## Sample split

| Sample | Tags | Months | Role |
|---|---|---|---|
| Training | prior01–prior12 | 2025 Jan–Dec | Already used for v2.35 model training |
| Validation | public01–public08 | 2026 Jan–Aug | Already used for v2.35 validation |
| Primary reserve | blind10–blind12 | 2024 Oct–Dec | Already used for v2.35 primary comparison |
| Confirmation reserve | blind07–blind09 | 2024 Jul–Sep | Already used for v2.35 secondary comparison |
| Fresh holdout | fresh09–fresh11 | 2026 Sep–Nov | NOT used in any earlier version, reserved here |

## Assumptions fixed before fresh scoring

- Fresh months are Exness public BTCUSDm and XAUUSDm tick archives. Check sizes and SHA256 hashes. Days 1–7 warm up; entries stop 15 minutes before month end; day 8 onward only. One position per symbol; same costs and risk rules as v2.30/v2.35.
- Frozen v2.35 model weights and thresholds in `final235/models.json`. Never refit on reserved or fresh months. The score is a ranking estimate, not a win probability.
- Entry experiments change one factor at a time on ranked BTC candidates: cost/ATR, spread/ATR, M5 momentum, M15 momentum, setup type, activity, body, wick, close location, tick confirmation, positive score, and abstain (skip BTC). Filters are comparisons, not combined searches.
- Exit experiments use the v2.35 candidate rules and the same bid/ask path walker. Variants: fixed limits, v2.35 adaptive (fade plus 45-second stall), adaptive without stall, stall at 60 seconds, stall at 90 seconds. All keep the same stop, target, trailing start and 0.01 lot.
- A BTC candidate is acceptable only if, on the 2024 primary and confirmation reserves *and* existing 2026 validation (where cached candidates exist), it has at least 50 completed trades, positive net after costs, positive net at $0.05 stress, and positive net after removing the best day. For fresh months, apply the same checks once, with no parameter changes after seeing results.
- Compare v2.30 both symbols, v2.34 both, v2.35 both, fixed pairing (BTC 2.35 + gold 2.30), gold 2.30 alone, and the selected v2.36 candidate.
- Report per symbol, per month, per exit reason: trades, wins, win rate, net, mean, closed drawdown, profit factor, spread and fee sums, best-day sensitivity, active days, positive days, gaps and unresolved tickets.
- Do not claim profits or deployment readiness. Stay in Phase 1.

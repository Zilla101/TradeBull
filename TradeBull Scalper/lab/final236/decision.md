# v2.36 pre-holdout decision (frozen before scoring Sep–Nov 2026)

Date: 2026-12-24. Based only on already-used data (2025 training, 2026 Jan–Aug validation, 2024 Oct–Dec primary, 2024 Jul–Sep confirmation).

## Entry experiments (31 single-factor variants, entry_experiments.csv)

- Every ranked BTC variant lost money on 2025 training and 2026 validation. No single factor made BTC positive on both 2024 reserves and existing validation.
- Best 2024 diagnostic was `activity >= 1.0` (relative tick volume at signal bar vs prior 20-bar mean): primary BTC +$1.78 on 16 trades, confirmation +$2.48 on 2 trades. It still lost $14.96 on training and $2.77 on validation and failed the 50-trade minimum on both 2024 reserves.
- `cost/ATR <= 0.10` reduced validation loss to −$4.40 but was near zero on primary (+$0.01, 12 trades) and lost on confirmation (−$1.14, 1 trade).
- Liquidity-sweep ranked candidates did not reach the frozen ranking threshold. Unranked sweep lost on training and validation. Breakout and continuation lost across all samples.
- Pairing with gold 2.30 reduced gold-alone net in every existing sample (validation 41.27 vs 77.72; primary 6.69 vs 7.06; confirmation 3.92 vs 5.34; training −64.02 vs −50.23).

## Exit experiments (2024 reserves, exit_experiments.csv)

- v2.35 adaptive exits (`adapt`) were best for ranked BTC in both reserves: primary −$0.37 vs fixed −$10.79, no-stall −$8.73, stall60 −$6.04; confirmation −$1.42 vs fixed −$2.75, no-stall −$1.88, stall60 −$1.87.
- Removing or delaying the stall exit did not help despite stall being a large loss group. Keep v2.35 adaptive exits unchanged.

## Frozen v2.36 conclusion and holdout plan

1. Main recommendation: abstain from BTC. Keep v2.30 gold alone as the control.
2. No BTC filter is promoted. Only two diagnostic BTC variants are frozen for the fresh holdout: `v235 ranked adapt` (unchanged control) and `activity >= 1.0 ranked adapt` (best 2024 single-factor diagnostic).
3. Fresh holdout: Sep, Oct, Nov 2026 (fresh09–fresh11), Exness BTCUSDm/XAUUSDm archives with SHA256 recorded in archives236.csv. No parameter changes after this point.
4. Evaluate fresh: v2.30 both, v2.34 both, v2.35 both, pairing BTC 2.35 + gold 2.30, gold 2.30 alone, activity candidate + gold 2.30, activity candidate BTC alone. Report all checks honestly, including failures.

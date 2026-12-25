# v2.37 old-data run | partial status

Date: 2026-12-25. Research only. No orders. Fresh holdout `fresh09–fresh11` stayed sealed.

## What ran

- Old 2024 primary reserve: `blind10–blind12` (Oct–Dec 2024).
- Old 2024 confirmation reserve: `blind07–blind09` (Jul–Sep 2024).
- All 16 frozen variants from `protocol.md`.
- Entry, model weights, stop, trailing, fade, 45s stall, costs and portfolio rules are unchanged from v2.36.
- Base `T15_90` reproduces frozen v2.36 BTC adapt outcomes exactly: primary −$0.37, confirmation −$1.42.
- Gold v2.30 control reproduces exactly: primary +$7.06, confirmation +$5.34.

## Not run yet

Training (`prior03, prior06–prior12`) and validation (`public01–public08`) need BTC quote caches. Only cached candidate rows exist locally for those months; quote files are absent. I did not download anything because the frozen protocol says no new download. Fresh holdout were not opened.

## Results, budget cost, BTC alone

| Variant | Primary trades | Primary net | Primary ex-best day | Primary $0.05 stress | Confirmation trades | Confirmation net | Confirmation ex-best day | Confirmation $0.05 stress |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T15_90 (v2.36 base) | 45 | −0.37 | −2.53 | −2.62 | 9 | −1.42 | −3.22 | −1.87 |
| T15_180 | 45 | +0.09 | −2.50 | −2.15 | 9 | −1.42 | −3.22 | −1.87 |
| T15_300 | 45 | +0.09 | −2.50 | −2.15 | 9 | −1.42 | −3.22 | −1.87 |
| T15_600 | 45 | +0.09 | −2.50 | −2.15 | 9 | −1.42 | −3.22 | −1.87 |
| T20_90 | 45 | −0.44 | −2.51 | −2.69 | 9 | −0.82 | −3.22 | −1.27 |
| T20_180 | 45 | +0.62 | −2.57 | −1.62 | 9 | −0.82 | −3.22 | −1.27 |
| T20_300 | 45 | +0.62 | −2.57 | −1.62 | 9 | −0.82 | −3.22 | −1.27 |
| T20_600 | 45 | +0.62 | −2.57 | −1.62 | 9 | −0.82 | −3.22 | −1.27 |
| T25_90 | 45 | +0.76 | −1.91 | −1.49 | 9 | −0.22 | −3.22 | −0.67 |
| T25_180 | 45 | +2.42 | −1.37 | +0.18 | 9 | −0.22 | −3.22 | −0.67 |
| T25_300 | 45 | +2.42 | −1.37 | +0.18 | 9 | −0.22 | −3.22 | −0.67 |
| T25_600 | 45 | +2.42 | −1.37 | +0.18 | 9 | −0.22 | −3.22 | −0.67 |
| T30_90 | 45 | +1.96 | −1.31 | −0.29 | 9 | −1.13 | −3.22 | −1.58 |
| T30_180 | 45 | +2.80 | −0.47 | +0.56 | 9 | −1.13 | −3.22 | −1.58 |
| T30_300 | 45 | +2.80 | −0.47 | +0.56 | 9 | −1.13 | −3.22 | −1.58 |
| T30_600 | 45 | +2.80 | −0.47 | +0.56 | 9 | −1.13 | −3.22 | −1.58 |
| Gold v2.30 control | 42 | +7.06 | −1.73 | — | 24 | +5.34 | +0.55 | — |

Pair (BTC + gold) nets are in `sample_summary237.csv`.

## What the results show

- No variant passes the frozen rule on the available old data. Confirmation is negative for every variant, all counts are below 50 trades, and every ex-best-day value is negative.
- Raising the target from 1.5 ATR to 2.5–3.0 ATR helped primary. Example: T30_180 went from −$0.37 to +$2.80. It still lost in confirmation.
- Changing the time limit from 180s to 300s or 600s did nothing. The 45-second stall and fade exits end trades before 180 seconds, so the longer time limit never binds. Only the 90s limit cut some trades early (3 time exits in primary).
- Gold v2.30 still beat every BTC variant in both 2024 reserves.
- Because 13 of 16 variants are identical between 180s and 600s, the time-limit lever is weak with stall and fade frozen.

## Gate status

Old-data gate is incomplete: training and validation could not be scored without quote files. Fresh holdout stays sealed. BTC stays research only. Do not promote, do not enable Algo Trading, stay in Phase 1.

## Files

- `engine237.py`: offline runner and exit walker.
- `sample_summary237.csv`: sample-level metrics and costs.
- `exit_experiments237.csv`: per-month metrics by variant and fee/scope.
- `monthly237.csv`: month net by sample and variant.
- `exit_reasons237.csv`: exit reasons by sample, variant and month.
- `ledger237.csv`: every simulated BTC candidate row.
- `run237.log`: console output.

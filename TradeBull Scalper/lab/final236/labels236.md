# v2.36 trade labels

Labels for trades already entered in the offline v2.36 research ledgers.
The source is the downloaded Exness tick history rebuilt by the v2.36 pipeline.
No new trades were made. No orders were sent. No frozen rule changed.

- Comparison ledger trades: 12412 in labeled_trades236.csv
- Entry-experiment trades: 27140 in labeled_entry_trades236.csv

Each labeled row has: strategy, entry setup and label, exit reason and label, direction, UTC entry and exit times, hold time, size 0.01 lot, net USD and win/loss.

## Strategies in comparison236_ledger.csv

| Strategy | Trades | Net USD |
|---|---|---|
| v2.30 both symbols | 3407 | -310.83 |
| v2.34 both symbols | 1843 | -342.9 |
| v2.35 both symbols | 3321 | -503.11 |
| BTC v2.35 + gold v2.30 pairing | 1893 | -100.13 |
| Gold v2.30 only (control) | 761 | -5.45 |
| v2.36 activity BTC + gold v2.30 | 974 | -32.84 |
| v2.36 activity BTC only | 213 | -27.39 |

## Entry labels in comparison ledger

| Entry label | Trades |
|---|---|
| v2.35 continuation setup near the 10-bar mean | 4169 |
| v2.30 gold continuation candle with M15 alignment and room check | 3044 |
| v2.30 BTC EMA9 pullback with M15 alignment | 1563 |
| v2.34 BTC range reclaim | 1336 |
| v2.30 BTC strong-momentum pullback with M15 alignment | 1083 |
| v2.34 gold EMA rejection | 507 |
| v2.35 continuation setup near the 10-bar mean with activity at least 1.0 | 426 |
| v2.35 breakout through the prior 20-bar extreme | 212 |
| v2.35 liquidity sweep of the prior 20-bar extreme | 72 |

## Exit labels in comparison ledger

| Exit label | Trades |
|---|---|
| Stop loss hit (trailing stop may be above or below entry) | 5703 |
| Take profit target hit | 2229 |
| Adaptive stall exit: no 0.2 ATR gain by 45 seconds | 2035 |
| Adaptive fade exit: gave back 45% of the best gain after 0.4 ATR and 15 seconds | 1541 |
| Time limit reached (90-second limit) | 545 |
| Time limit reached (15-minute limit) | 195 |
| Time limit reached (5-minute limit) | 106 |
| Time limit reached (7-minute limit) | 58 |

## Entry-experiment strategies in entry_ledger.csv

| Variant label | Trades | Net USD |
|---|---|---|
| BTC v2.35 ranked + adaptive exits | 1132 | -94.68 |
| BTC v2.35 ranked + fixed exits | 1122 | -104.32 |
| BTC v2.35 ranked + cost/ATR at most 0.18 | 1044 | -88.11 |
| BTC v2.35 ranked + cost/ATR at most 0.15 | 926 | -73.8 |
| BTC v2.35 ranked + cost/ATR at most 0.12 | 667 | -66.28 |
| BTC v2.35 ranked + cost/ATR at most 0.10 | 452 | -52.84 |
| BTC v2.35 ranked + spread/ATR at most 0.15 | 934 | -77.31 |
| BTC v2.35 ranked + spread/ATR at most 0.12 | 681 | -67.53 |
| BTC v2.35 ranked + spread/ATR at most 0.10 | 460 | -52.19 |
| BTC v2.35 ranked + M5 momentum at least 0.5 ATR | 1089 | -90.45 |
| BTC v2.35 ranked + M5 momentum at least 1.0 ATR | 1038 | -90.24 |
| BTC v2.35 ranked + M5 momentum at least 1.5 ATR | 948 | -86.4 |
| BTC v2.35 ranked + M15 momentum at least 1.0 ATR | 1033 | -82.95 |
| BTC v2.35 ranked + M15 momentum at least 2.0 ATR | 903 | -75.84 |
| BTC v2.35 ranked + M15 momentum at least 3.0 ATR | 773 | -74.7 |
| BTC v2.35 ranked + setup breakout | 1 | 0.38 |
| BTC v2.35 ranked + setup continuation | 1131 | -95.06 |
| BTC v2.35 ranked + activity at least 1.0 | 213 | -27.39 |
| BTC v2.35 ranked + activity below 1.0 | 922 | -68.97 |
| BTC v2.35 ranked + body at least 0.4 ATR | 907 | -72.18 |
| BTC v2.35 ranked + body at least 0.7 ATR | 466 | -50.38 |
| BTC v2.35 ranked + wick at most 0.20 ATR | 813 | -72.08 |
| BTC v2.35 ranked + close beyond prior wall at least 0.5 ATR | 1 | 0.38 |
| BTC v2.35 ranked + tick confirmation at least 0.10 ATR | 549 | -39.02 |
| BTC v2.35 ranked + tick confirmation at least 0.20 ATR | 217 | -12.16 |
| BTC unranked sweep setup | 110 | -14.41 |
| BTC unranked breakout setup | 2960 | -459.24 |
| BTC unranked continuation setup | 5648 | -794.14 |

## Exit rules

- SL = stop loss hit. The trailing stop may have moved into profit.
- TP = take profit target hit.
- time = time limit reached. The limit is 15 minutes for v2.30, 5 minutes for v2.34 BTC, 7 minutes for v2.34 gold, and 90 seconds for v2.35 and v2.36.
- fade = adaptive exit after 0.4 ATR best gain and 15 seconds, when gain falls to 55% of the best gain.
- stall = adaptive exit at 45 seconds when best gain is below 0.2 ATR.
- gap and end do not occur in the accepted ledgers because the portfolio rule excludes unresolved paths.

## Limits

- All trades are hypothetical at 0.01 lot per instrument.
- Entry experiments use 25 of 29 windows because cached scores exist only for 8 training months.
- The entry ledger covers BTC only. The comparison ledger covers both symbols.

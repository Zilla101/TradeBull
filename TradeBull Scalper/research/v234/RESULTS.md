# TradeBull v2.34 | Keep in research

v2.34 failed the frozen profitability and sample-size checks. No deployment or trading. v2.30 performed best in this historical sample, but its BTC trades lost money, and its gold gain rests on 27 trades.

## Previously unused dates

[Exness public tick archives](https://www.exness.com/tick-history/) for BTCUSDm and XAUUSDm, January–March 2025. Score each month from day eight through month end UTC, using the first week for indicator warmup. No new entries during the final 15 minutes. This is an earlier, reserved historical period, not a prospective trial. The comparison used 44,705,212 post-warmup quotes. Two out-of-order BTC March blocks were stably sorted before all runs. No adjacent identical quotes in these windows, no BTC breaks over two hours and no unresolved positions in the comparison. Gold includes closures. No invented quotes.

| Version | Trades | Win rate | BTC net | Gold net | Total | Closed drawdown | Profit factor |
|---|---:|---:|---:|---:|---:|---:|---:|
|2.30|39|51.28%|−5.83|+12.01|+6.18|8.61|1.214|
|2.33|127|49.61%|+1.12|−23.34|−22.22|34.96|0.730|
|2.34|94|34.04%|−16.31|−16.88|−33.19|33.19|0.538|

USD simulated at 0.01 lot per instrument after spread and a ten-point execution allowance. v2.34 lost $11.76 in January, $15.45 in February and $5.98 in March. With spread alone it lost $32.96. At five and ten cents of extra round-trip cost the losses were $37.66 and $42.37. A descriptive bootstrap of active days gave a 95% range of −$59.09 to −$9.25 for v2.34 and −$11.24 to +$22.17 for v2.30. Resampling ignores dependence across days and cannot establish future performance.

## BTCUSD

The previous 1.5× activity threshold became an 0.8× minimum combined with a full ATR candle and a rejection back inside the previous 20-minute range. The new setup and stricter 16% ATR cost gate changed together. Trade count rose from six to 76. Of these, 23 targets earned $27.60 and 53 stops lost $43.91. Cost blocked 1,138 further potential entries. The price move at midpoint was worth +$5.39 at the same exit times. Spread and capped favorable overshoot consumed $21.65 before extra allowance and rounding.

All 76 target and stop distances hit the $120 and $80 price-distance limits. Median spread was $28.96 in quote price, about 36% of stop distance. A post-score diagnostic removed both limits on the same entries. The loss grew to $33.64. That diagnostic ignores changes in occupancy and increases risk. It was rejected.

## XAUUSD

A stronger EMA slope and separation, a rejection wick, 90% relative tick activity and a tighter 12% ATR friction cap reduced entries from 121 to 18. Five targets earned $10.28, twelve stops lost $27.61 combined, including three profitable stops, and one timeout gained $0.45. Loss per ticket worsened from $0.19 to $0.94. Mean executable returns per entry including allowance, ignoring actual exit timing, were negative across all four horizons.

| Gold strategy | 15 seconds | 30 seconds | 60 seconds | 120 seconds |
|---|---:|---:|---:|---:|
|2.30|−0.147|−0.165|−0.012|−0.186|
|2.33|−0.141|−0.161|−0.145|−0.153|
|2.34|−0.295|−0.263|−0.333|−0.798|

On the same 18 entries, three minutes lost $19.42 and seven minutes lost $16.88. The older 388-trade sample showed the opposite, losing $45.28 at three minutes and $89.21 at seven. Fewer timeout losses can mean more losing stops.

### Separate gold timing test

Reapplying occupancy and recovery at each time limit gives the following simulated gold results. The exploratory 30-second rule was chosen using older data, then tested separately from the frozen build.

| Limit | Older 17 windows | Older at five cents | Reserved Q1 | Q1 at five cents |
|---|---:|---:|---:|---:|
|30 seconds|+7.18|−8.66|−4.27|−5.03|
|3 minutes|−43.24|−58.81|−17.26|−18.02|
|7 minutes|−89.21|−104.74|−16.88|−17.60|

## Earlier data and verification

From April 2025 through August 2026, using earlier research windows and their existing coverage limits, v2.30 lost $180.59 on 1,984 trades, v2.33 lost $219.67 on 2,140 and v2.34 lost $255.83 on 1,081. v2.30 gold alone gained $15.48 on these earlier windows but fell to −$7.48 with a five-cent allowance. Neither a version switch nor a lot increase is supported.

The shadow source compiled with zero warnings and errors. Directional, activity boundary, timing, trailing and risk tests passed. A separate audit matched all 94 v2.34 entries and exits against raw quotes. Replays include 21 completed candles before each entry. Offline tests use translated scalar functions and an independent simulation. They do not validate native execution, actual account fees, terminal news filtering or routing. No live or demo orders were sent. The originally active source was unchanged.

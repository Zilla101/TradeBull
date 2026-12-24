# TradeBull 2.33 | Offline research

Open replay.html in a browser, choose a market and press Play. The separate regression replay contains earlier examples. SL is a stop fill and can be profitable if the stop has moved beyond entry. Time means the holding limit was reached. No broker connection is used. Do not attach any historical source files to MT5.

## Reproduction
Use Python with numpy and pandas plus Node.js on PATH. From the extracted package root, run the following in order. The supplied candidate ledgers allow rescoring without fresh downloads.

```
node final233/test.cjs
python final230/test_policy.py
python final233/report.py regression prior07 prior08 prior09 prior10 prior11 prior12 public01 public02 public03 public04 public05 public06 public07 public08
python final233/report.py holdout prior04 prior05 prior06
python final233/view.py holdout prior04 prior05 prior06
node final233/check_view.cjs outputs/TradeBull-2.33-replay.html
```

For full tick regeneration, run python final233/fetch.py first, verify the six files against final233/archives.csv and then run python final233/pipeline233.py before rescoring. The queue waits for all expected files. Raw Exness data is excluded. Offline algorithms translate selected MQL functions and model position management separately. This does not verify native MT5 fills, latency, calendar behavior, real account costs or chart rendering. See protocol.md under final233 for the precommitted rules.

## Research notes
The [Vault post](https://x.com/nonepcbl/status/2135521359098773705) led to [the pinned collection](https://github.com/brainbrick-trades/The-Quant-Trading-Vault/tree/c9d6fa49486855899a92fea65004f440533049aa). Inventory scan covered 5,806 non-README entries. File counts do not establish distinct or profitable systems. Only selected examples received manual review. No downloaded strategy was executed.

- [Donchian](https://github.com/brainbrick-trades/The-Quant-Trading-Vault/blob/c9d6fa49486855899a92fea65004f440533049aa/strategies/Donchian-Breakout-no-repaint.md) inspired the previous range test. [Activity filter](https://github.com/brainbrick-trades/The-Quant-Trading-Vault/blob/c9d6fa49486855899a92fea65004f440533049aa/strategies/Scalping-Strategy-with-Volume-and-VWAP-Confirmation.md) adapted to quote counts, which do not measure exchange volume.
- [EMA and ATR](https://github.com/brainbrick-trades/The-Quant-Trading-Vault/blob/c9d6fa49486855899a92fea65004f440533049aa/strategies/Hybrid-Keltner-Channel-EMA-Based-Trading-System-with-ATR-Risk-Management.md) informed gold pullbacks. [Another example](https://github.com/brainbrick-trades/The-Quant-Trading-Vault/blob/c9d6fa49486855899a92fea65004f440533049aa/strategies/Keltner-Channel-Pullback-Strategy.md) labels a long entry SELL, a reason to verify direction explicitly.
- [Nevsky](https://x.com/0xNevsky/status/2135731388909248926) and [Myttle](https://x.com/xmyttle/status/2131753393865515153) informed testing discipline. [David](https://x.com/davidddottech/status/2135797585592094900) suggested dips and breakouts. [Market feeds](https://x.com/x_insider4/status/2135788460132716590) require information absent from these quotes. [Performance claims](https://x.com/virginia01x/status/2135788214174552080) were not treated as evidence.
- Cross-checks included [Freqtrade lookahead analysis](https://www.freqtrade.io/en/stable/lookahead-analysis/) and [backtesting.py spread accounting](https://github.com/kernc/backtesting.py/blob/master/backtesting/backtesting.py). The harness checks truncated indicator histories and uses actual bid and ask separately from execution allowances.


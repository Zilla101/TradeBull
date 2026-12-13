# Sources - mql5.com + socials (X)

Checked 2026-12-11. No paid Market EA copied; findings folded into defaults/presets where they help latency/risk.

| Source | Use |
|---|---|
| [MQL5 docs - OnTick](https://www.mql5.com/en/docs/eventhandlers/ontick) / [OrderSend](https://www.mql5.com/en/docs/trading/ordersend) / [MqlTick](https://www.mql5.com/en/docs/structs/mqltick) | EA is OnTick-only, cached indicators on new M1 bar, single OrderSend via CTrade, deviation + magic set once in OnInit. |
| [MQL5 Articles - tick series](https://www.mql5.com/en/articles/series/ticks) | Tester mode: Every tick based on real ticks. Generated ticks only for logic smoke-tests, not scalping validation. |
| [MQL5 CodeBase - XAUUSD scalper](https://www.mql5.com/en/code/mql5/experts/all?search=XAUUSD+scalper) / [gold scalper](https://www.mql5.com/en/code/search?search=gold+scalper) | Reference only. Vet any CodeBase EA for per-tick heavy loops, retry spam, martingale/grid before trusting. Not vendored here. |
| [MQL5 Market - scalper XAUUSD](https://www.mql5.com/en/market/mt5/expert?q=scalper+xauusd) / [gold scalper](https://www.mql5.com/en/market/mt5/expert?q=gold+scalper) | Prebuilt EAs exist; buying without real-tick backtest + demo forward test on your broker is the main trap. |

## Social/X consensus (hygiene rules, not edge; no profit guarantees)

| Factor | Adopted |
|---|---|
| Latency | VPS same-region as broker MT5 server (<15ms ideally); disable chart rendering/Windows updates; no retry loop in EA. Not code - your infra choice. |
| Spread filter | XAUUSD preset caps spread at 35 pts (2-digit = $0.35); BTCUSD at 3000 pts ($30 at 2-digit). Rule: spread < ~15% of SL distance. Retune for 3-digit brokers. |
| News blackout | Block ~15 min around NFP/CPI/FOMC/Powell. NOT yet in EA - next upgrade via MQL5 Economic Calendar (CalendarValueHistory). Until then: don't run live into red-folder news. |
| Logic hygiene | London/NY overlap only, 1 position/symbol, daily-loss kill-switch, real-tick backtest with slippage. EA enforces 1 position + cooldown + max-hold; session/daily-loss filters manual for now. |

> [!WARNING]
> X posts claiming guaranteed scalping profits are marketing. Only trustworthy validation: real-tick backtest on your broker data -> demo forward test -> small live. Spread/slippage/news dominate if ignored.

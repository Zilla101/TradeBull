"""
TradeBull live/autonomous loop.

Scan → quant+book filter → position gates → size by real balance → execute
Every cycle: settle resolves, mark books, stop/trail exits.
"""

import time
import sys
import signal

from market_analyzer import MarketAnalyzer
from trade_executor import TradeExecutor
from telegram_alerter import TelegramAlerter
from position_manager import PositionManager
from balance import get_balance_service
from sqlite_store import get_store
from config import config


def signal_handler(sig, frame):
    print("\n[!] Shutdown signal received. Cleaning up...")
    sys.exit(0)


signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


def main():
    print("=======================================")
    print("     TRADEBULL AUTONOMOUS BOT")
    print("=======================================")
    print(f"[*] Mode: {config.TRADE_ALLOCATION_MODE.upper()}")
    print(f"[*] Max/trade: ${config.MAX_TRADE_AMOUNT_USD}")
    print(f"[*] Precision: {config.PRECISION_MODE} target≥{config.TARGET_ACCURACY:.0%}")
    print(f"[*] Book filter: spread≤{config.MAX_BOOK_SPREAD} depth≥${config.MIN_BOOK_DEPTH_USD}")
    print(f"[*] Min hours to resolve: {config.MIN_HOURS_TO_RESOLVE}")
    print("\n[+] Initializing...")

    analyzer = MarketAnalyzer()
    executor = TradeExecutor()
    alerter = TelegramAlerter()
    store = get_store()
    bal = get_balance_service()
    positions = PositionManager(
        paper=(str(config.TRADE_ALLOCATION_MODE).lower() != "auto"),
        initial_balance=config.LIVE_BANKROLL_USD,
    )

    # Seed bankroll from chain/CLOB when possible
    binfo = bal.get_bankroll_usd(executor.client)
    print(f"[*] Bankroll ${binfo['usd']:.2f} source={binfo['source']}")
    positions.balance = float(binfo["usd"])
    positions.session_start_balance = float(binfo["usd"])
    positions.initial_capital = float(binfo["usd"])
    executor.set_bankroll(float(binfo["usd"]))
    store.log_event("boot", f"bankroll {binfo['usd']} via {binfo['source']}", binfo)

    alerter.send_alert(
        f"TradeBull online | mode={config.TRADE_ALLOCATION_MODE} | "
        f"bankroll=${binfo['usd']:.2f}"
    )

    scan_interval = config.SCAN_INTERVAL_SECONDS

    try:
        while True:
            # ── maintenance ──────────────────────────────────────────────
            tick = positions.tick()
            print(
                f"\n=== TICK cash=${tick['cash']:.2f} equity=${tick['equity']:.2f} "
                f"open={tick['open']} closed={tick['closed']} settled={tick['settled']}"
            )

            # refresh live bankroll periodically
            binfo = bal.get_bankroll_usd(executor.client)
            if binfo["usd"] > 0:
                executor.set_bankroll(float(binfo["usd"]))
                # don't overwrite paper cash mid-session unless live
                if str(config.TRADE_ALLOCATION_MODE).lower() == "auto":
                    positions.balance = max(positions.balance, 0.0)

            print("=== SCANNING POLYMARKET UNIVERSE ===")
            deep = int(getattr(config, "SCAN_DEEP_LIMIT", 40) or 40)
            events = analyzer.fetch_active_markets(limit=deep)
            if not events:
                print("[WARN] No markets from API.")
            else:
                print(f"[*] Deep-analyzing {len(events)} ranked candidates")
                for event in events:
                    title = event.get("title", "Unknown Event")
                    try:
                        analysis = analyzer.analyze_market_gap(event)
                    except Exception as e:
                        print(f"[ERROR] analyze {title[:40]}: {e}")
                        continue
                    if not isinstance(analysis, dict):
                        continue

                    decision = analysis.get("decision", "AVOID")
                    reason = str(analysis.get("reason", "N/A"))
                    confidence = float(analysis.get("confidence", 0) or 0)
                    est_p = float(analysis.get("estimated_p") or 0)
                    bucket = str(analysis.get("accuracy_bucket") or "")

                    precision_ok = (
                        (not config.PRECISION_MODE)
                        or bucket in ("arb", "p90", "p90_favorite", "p85")
                        or est_p >= config.TARGET_ACCURACY
                    )
                    conf_ok = (
                        config.PRECISION_MODE
                        or confidence >= config.CONFIDENCE_THRESHOLD
                    )

                    if (
                        decision in ("BUY_YES", "BUY_NO", "ARB_BOTH")
                        and precision_ok
                        and conf_ok
                    ):
                        ok, why = positions.can_open(analysis)
                        if not ok:
                            print(f"[POS] skip {title[:40]}: {why}")
                            continue

                        # size
                        kelly = float(analysis.get("kelly_bet_fraction") or 0)
                        if kelly <= 0:
                            continue
                        equity = positions.equity()
                        raw = kelly * equity
                        amount = bal.size_cap_usd(raw, executor.client)
                        amount = min(amount, positions.balance)
                        if amount < 1.0:
                            print(f"[SIZE] too small ${amount:.2f}")
                            continue

                        print(
                            f"\n[SIGNAL: {decision}] p={est_p:.0%} bucket={bucket} "
                            f"| ${amount:.2f} | {title[:50]}"
                        )
                        print(f"[*] {reason[:160]}")

                        alerter.send_alert(
                            f"SIGNAL {decision}\n{title}\n"
                            f"p={est_p:.0%} ${amount:.2f}\n{reason[:180]}"
                        )

                        # paper book always; live only if auto
                        pos = positions.open_from_analysis(analysis, amount)
                        if pos and str(config.TRADE_ALLOCATION_MODE).lower() == "auto":
                            executor.execute_trade(analysis, title)
                            store.log_fill(
                                {
                                    "order_id": "submitted",
                                    "market_id": analysis.get("market_id"),
                                    "side": decision,
                                    "price": analysis.get("entry_price"),
                                    "size": amount,
                                    "status": "submitted",
                                }
                            )
                        time.sleep(0.5)
                    elif decision == "HOLD":
                        pass
                    else:
                        if confidence > 0.5:
                            print(
                                f"[INFO] {decision} {confidence*100:.0f}% "
                                f"{title[:40]}"
                            )

            print(f"\n[-] Sleep {scan_interval}s... store={store.summary()}")
            time.sleep(scan_interval)

    except KeyboardInterrupt:
        print("\n[!] Shutdown.")
        alerter.send_alert("TradeBull shutting down.")
        store.log_event("shutdown", "user interrupt", positions.summary())
        sys.exit(0)


if __name__ == "__main__":
    main()

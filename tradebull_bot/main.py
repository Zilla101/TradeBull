import time
import sys
import signal
from market_analyzer import MarketAnalyzer
from trade_executor import TradeExecutor
from telegram_alerter import TelegramAlerter
from config import config

def signal_handler(sig, frame):
    print("\n[!] Shutdown signal received. Cleaning up...")
    # Add any cleanup logic here (e.g. closing sockets)
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

def main():
    print("=======================================")
    print("     TRADEBULL AUTONOMOUS AI BOT       ")
    print("=======================================")
    print(f"[*] Allocation Mode: {config.TRADE_ALLOCATION_MODE.upper()}")
    print(f"[*] Max Risk Per Trade: ${config.MAX_TRADE_AMOUNT_USD}")
    print("\n[+] Initializing Components...")
    
    analyzer = MarketAnalyzer()
    executor = TradeExecutor()
    alerter = TelegramAlerter()
    
    alerter.send_alert("🚀 TradeBull Bot initialized! Commencing autonomous scans.")
    
    # Autonomous Scan Loop
    scan_interval_seconds = 30
    
    try:
        while True:
            print("\n=== TRADING BOT: SCANNING MARKETS ===")
            events = analyzer.fetch_active_markets()
            
            if not events:
                print("[WARN] No markets retrieved from API.")
            else:
                for event in events:
                    title = event.get("title", "Unknown Event")
                    analysis, history = analyzer.analyze_market_gap(event)
                    decision = analysis.get("decision", "AVOID")
                    reason = analysis.get("reason", "N/A")
                    confidence = analysis.get("confidence", 0)
                    
                    if decision in ["BUY_YES", "BUY_NO"] and confidence >= config.MIN_CONFIDENCE_TO_TRADE:
                        print(f"\n[SIGNAL: {decision}] Confidence: {confidence*100:.0f}% | Market: '{title}'")
                        print(f"[*] Reason: {reason}")
                        
                        alerter.send_alert(f"🚨 SIGNAL DETECTED: {decision}\nMarket: {title}\nReason: {reason}")
                        executor.execute_trade(analysis, title)
                        
                        # Prevents spamming trades
                        time.sleep(2)
                        
                    elif decision == "HOLD":
                        # Silent monitoring for HOLD to avoid logs spam
                        pass
                    else:
                        # Avoided or low confidence
                        if confidence > 0.5:
                            print(
                                f"[INFO] Skipped (Conf {confidence*100:.0f}% | "
                                f"Latency {analysis.get('api_latency_ms') or 'n/a'}ms | "
                                f"Regime {analysis.get('market_regime', 'unknown')}): {title}"
                            )

            print(f"\n[-] Sleeping for {scan_interval_seconds} seconds before next scan...")
            time.sleep(scan_interval_seconds)
            
    except KeyboardInterrupt:
        print("\n[!] Bot shutdown by user. Exiting gracefully.")
        alerter.send_alert("💤 TradeBull Bot shutting down. Autonomous scans halted.")
        sys.exit(0)

if __name__ == "__main__":
    main()

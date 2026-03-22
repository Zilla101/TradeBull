import time
import sys
from market_analyzer import MarketAnalyzer
from trade_executor import TradeExecutor
from telegram_alerter import TelegramAlerter
from config import config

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
                    decision = analyzer.analyze_market_gap(event)
                    
                    if decision in ["BUY_YES", "BUY_NO"]:
                        print(f"[SIGNAL: {decision}] Gap detected on: '{title}'")
                        alerter.send_alert(f"🚨 SIGNAL DETECTED: {decision}\nMarket: {title}")
                        executor.execute_trade(decision, title)
                        alerter.send_alert(f"✅ Trade Executed on {title}\nAction: {decision} | Size: ${config.MAX_TRADE_AMOUNT_USD}\nMode: {config.TRADE_ALLOCATION_MODE}")
                        
                        # Prevents spamming trades
                        time.sleep(2)
                        
                    elif decision == "HOLD":
                        print(f"[SIGNAL: HOLD] Monitoring: '{title}'")

            print(f"[-] Sleeping for {scan_interval_seconds} seconds before next scan...")
            time.sleep(scan_interval_seconds)
            
    except KeyboardInterrupt:
        print("\n[!] Bot shutdown by user. Exiting gracefully.")
        alerter.send_alert("💤 TradeBull Bot shutting down. Autonomous scans halted.")
        sys.exit(0)

if __name__ == "__main__":
    main()

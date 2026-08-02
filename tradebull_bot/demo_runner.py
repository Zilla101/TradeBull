import json
import os
import time
from typing import Dict, Any
from market_analyzer import MarketAnalyzer, kelly_fraction
from config import config
from trade_utils import cap_profit

class DemoRunner:
    """Simulation engine for paper trading with virtual capital."""
    
    def __init__(self, initial_balance: float = 1000.0):
        self.balance       = initial_balance
        self.initial_capital = initial_balance
        self.analyzer      = MarketAnalyzer()
        self.trades        = []
        self.demo_log      = "dashboard/data.json"
        # Risk parameters (configurable via .env)
        self.stop_loss_pct    = float(os.getenv("STOP_LOSS_PCT",    "5.0"))   # close at -5%
        self.trailing_stop_pct = float(os.getenv("TRAILING_STOP_PCT", "3.0"))  # trail 3% from peak

    def simulate_trade(self, decision: Dict[str, Any]):
        """Simulates an entry using Kelly-fraction position sizing."""
        # ── Mandatory Kelly sizing ────────────────────────────────────────────
        p = float(decision.get("confidence", 0.5))
        kelly = float(decision.get("kelly_bet_fraction") or kelly_fraction(p))

        # FIXED: Do NOT impose an artificial $10 minimum floor.
        # If Kelly says bet $0, that means there's no edge — respect the math.
        if kelly <= 0.001:
            print(f"   [SKIP] Kelly fraction {kelly:.4f} is effectively zero — no edge to exploit.")
            return

        amount = kelly * self.balance
        amount = min(amount, config.MAX_TRADE_AMOUNT_USD)  # cap at config max

        # Fee estimation (realistic P&L tracking)
        estimated_fee = amount * config.EXCHANGE_FEE_RATE
        net_amount = amount - estimated_fee

        if self.balance < amount:
            print(f"   [!] Insufficient virtual balance (${self.balance:.2f}) for trade.")
            return

        trade = {
            "timestamp": time.strftime("%H:%M:%S"),
            "market_id": decision.get("market_id"),
            "side": decision.get("decision"),
            "amount": round(amount, 2),
            "net_amount": round(net_amount, 2),
            "estimated_fee": round(estimated_fee, 4),
            "kelly_fraction": round(kelly, 4),
            "entry_price": decision.get("entry_price", 0.50),
            "current_price": decision.get("entry_price", 0.50),
            "confidence": p,
            "reason": decision.get("reason"),
            "position_plan": decision.get("position_plan"),
            "instrument": decision.get("position_plan", {}).get("instrument", decision.get("instrument", "UNKNOWN")),
            "study_points": decision.get("study_points", []),
            "pnl": 0.0,
            "realized_pnl": 0.0,
            "realized_pnl_percent": 0.0,
            "cumulative_fees": round(estimated_fee, 4),
            "status": "OPEN"
        }

        self.balance -= amount
        self.trades.append(trade)
        self.save_logs()

        print(f"   [KELLY] f*={kelly:.2%} → Bet ${amount:.2f} (fee: ${estimated_fee:.4f}) | Remaining: ${self.balance:.2f}")

    def calculate_live_pnl(self):
        """Updates live P&L with stop-loss and trailing-stop logic."""
        for trade in self.trades:
            if trade.get("status") != "OPEN":
                continue

            entry   = float(trade.get("entry_price",   0.50) or 0.50)
            current = float(trade.get("current_price", entry) or entry)
            safe_entry = entry if entry > 0 else 0.0001

            # Raw P&L %
            if trade["side"] == "BUY_YES":
                pnl = ((current - safe_entry) / safe_entry) * 100
            else:
                pnl = ((safe_entry - current) / safe_entry) * 100

            trade["pnl"] = round(pnl, 4)

            # Track peak P&L for trailing stop
            peak = trade.get("peak_pnl", pnl)
            if pnl > peak:
                peak = pnl
            trade["peak_pnl"] = round(peak, 4)

            # ── Stop-loss: hard floor ───────────────────────────────────────
            if pnl <= -self.stop_loss_pct:
                trade["status"] = "CLOSED"
                trade["reason"] = f"STOP-LOSS: -{self.stop_loss_pct}% floor hit ({pnl:.2f}%). Position closed."
                amount = trade.get("amount", 0)
                gain = amount * (pnl / 100)
                capped = cap_profit(gain, self.initial_capital, cap_ratio=0.8)
                realized = capped
                trade["realized_pnl"] = round(realized, 2)
                trade["realized_pnl_percent"] = round(pnl, 4)
                self.balance += amount + capped
                print(f"   [STOP-LOSS] Trade closed at {pnl:.2f}%")
                continue

            # ── Trailing stop: lock in profits ────────────────────────────
            if peak > self.trailing_stop_pct and (peak - pnl) >= self.trailing_stop_pct:
                trade["status"] = "CLOSED"
                trade["reason"] = f"TRAILING-STOP: peaked {peak:.2f}% → pulled back to {pnl:.2f}%. Banking gains."
                amount = trade.get("amount", 0)
                gain = amount * (pnl / 100)
                capped = cap_profit(gain, self.initial_capital, cap_ratio=0.8)
                realized = capped
                trade["realized_pnl"] = round(realized, 2)
                trade["realized_pnl_percent"] = round(pnl, 4)
                self.balance += amount + capped
                print(f"   [TRAIL-STOP] Trade closed at {pnl:.2f}% (peak was {peak:.2f}%)")
                continue

            # ── Take profit: aggressive ceiling ────────────────────────────
            if pnl >= 20.0:
                trade["status"] = "CLOSED"
                trade["reason"] = f"TAKE-PROFIT: +{pnl:.2f}% target reached. Banking."
                amount = trade.get("amount", 0)
                gain = amount * (pnl / 100)
                capped = cap_profit(gain, self.initial_capital, cap_ratio=0.8)
                realized = capped
                trade["realized_pnl"] = round(realized, 2)
                trade["realized_pnl_percent"] = round(pnl, 4)
                self.balance += amount + capped
                print(f"   [TAKE-PROFIT] Trade closed at {pnl:.2f}%")

    def save_logs(self):
        # Update PnL before saving
        self.calculate_live_pnl()
        
        # Trim history to recent N entries to keep file size small and avoid frontend lag
        MAX_HISTORY = 300
        if len(self.trades) > MAX_HISTORY:
            self.trades = self.trades[-MAX_HISTORY:]

        with open(self.demo_log, "w") as f:
            # Calculate aggregated realized profit and loss
            total_profit = 0.0
            total_loss = 0.0
            for t in self.trades:
                rp = float(t.get("realized_pnl", 0.0) or 0.0)
                if rp >= 0:
                    total_profit += rp
                else:
                    total_loss += rp

            json.dump({
                "summary": {
                    "initial_capital": self.initial_capital,
                    "current_balance": self.balance,
                    "active_trades": len([t for t in self.trades if t.get('status') == "OPEN"]),
                    "total_trades": len(self.trades),
                    "total_profit": round(total_profit, 2),
                    "total_loss": round(total_loss, 2),
                    "net_realized": round(total_profit + total_loss, 2)
                },
                "history": self.trades
            }, f, indent=4)
        # Try sending a live push to the dashboard server (non-blocking)
        try:
            import requests
            url = os.getenv('DASHBOARD_PUSH_URL', 'http://localhost:8001/push')
            payload = {
                "summary": {
                    "initial_capital": self.initial_capital,
                    "current_balance": self.balance,
                    "active_trades": len([t for t in self.trades if t.get('status') == "OPEN"]),
                    "total_trades": len(self.trades)
                },
                "history": self.trades
            }
            # fire-and-forget with short timeout
            requests.post(url, json=payload, timeout=1)
        except Exception:
            pass

    def run_market_study_session(self):
        # Initialize log at start
        self.save_logs()
        
        print("\n" + "="*50)
        print("   TRADEBULL: 7-DAY MARKET STUDY & DEMO SESSION   ")
        print("="*50)
        print(f"[*] Starting Capital: ${self.initial_capital:.2f}")
        print("[*] Strategy: 7-Day Chart Quantitative Momentum")
        events = self.analyzer.fetch_active_markets(limit=5)

        # Build demo synthetic crypto pairs to broaden traded symbols (display only)
        demo_pairs = [
            ("BTC/USDT", "CRYPTO-BTC-USDT"),
            ("ETH/USDT", "CRYPTO-ETH-USDT"),
            ("SOL/USDT", "CRYPTO-SOL-USDT"),
            ("DOGE/USDT", "CRYPTO-DOGE-USDT"),
            ("SHIB/USDT", "CRYPTO-SHIB-USDT"),
            ("ADA/USDT", "CRYPTO-ADA-USDT")
        ]

        # Insert a few synthetic markets at the head so the dashboard shows crypto candles
        for sym, mid in reversed(demo_pairs[:4]):
            events.insert(0, {"title": f"{sym} DEMO PAIR", "markets": [{"id": mid, "outcomePrices": [0.34, 0.66]}]})

        if not events:
            print("[ERROR] Could not study markets. (Connection failed)")
            return

        # Continuous mode toggle or fixed-run loops
        run_continuous = os.getenv('RUN_CONTINUOUSLY', 'false').lower() in ('1','true','yes')
        run_loops = int(os.getenv('RUN_LOOPS', '0') or 0)
        loop_counter = 0

        # FIXED: proper loop control flow — "should_exit" breaks both loops
        should_exit = False

        while not should_exit:
            loop_counter += 1
            for event in events:
                print(f"\n[STUDYING] {event.get('title')[:60]}...")

                # The analyzer now performs a 7-day technical study
                decision, history = self.analyzer.analyze_market_gap(event)

                # Detailed Stats for the User
                side = decision.get("decision", "AVOID")
                reason = decision.get("reason", "No trend detected")
                # For visual study: Pass history charts to the dashboard
                decision["study_points"] = history.get("history_7d", [])

                # Step 2: Combine study with current live data
                confidence = decision.get("confidence", 0)
                print(f"   [ANALYSIS] Decision: {side} | Confidence: {confidence*100:.1f}%")
                print(f"   [STUDY LOG] {reason}")

                # We record every 'STUDY' even if no trade is made, to show graphs
                self.trades.append({
                    "timestamp": time.strftime("%H:%M:%S"),
                    "market_id": decision.get("market_id", history.get("asset")),
                    "market_title": event.get("title", "Unknown Market"),
                    "side": side,
                    "reason": reason,
                    "confidence": confidence,
                    "kelly_fraction": float(decision.get("kelly_bet_fraction", 0.0) or 0.0),
                    "evidence_quality": decision.get("evidence_quality", history.get("evidence_quality", "unknown")),
                    "data_source": decision.get("data_source", history.get("data_source", "unknown")),
                    "study_points": decision.get("study_points", []),
                    "status": "STUDY"
                })
                # Update 'last study price' for PnL simulation in open trades
                for t in self.trades:
                    if t.get("status") == "OPEN" and t.get("market_id") == decision.get("market_id"):
                        t["current_price"] = history.get("current_price", t["entry_price"])

                self.save_logs()

                if side in ["BUY_YES", "BUY_NO"]:
                    # Pass entry price for P&L tracking
                    decision["entry_price"] = history.get("current_price", 0.50)

                    # Kelly threshold: only trade if Kelly says stake > 0
                    kelly = float(decision.get("kelly_bet_fraction") or kelly_fraction(confidence))
                    if kelly > 0.01:
                        self.simulate_trade(decision)
                    else:
                        print(f"   [AVOID] Kelly fraction {kelly:.2%} too low — no edge.")
                else:
                    print(f"   [HOLD] Waiting for better 7-day momentum.")

                time.sleep(1) # Visual pacing
                self.save_logs()

            # After processing all events in this loop iteration:
            if run_loops > 0 and loop_counter >= run_loops:
                print(f"[INFO] Completed requested {run_loops} loops. Exiting demo run.")
                should_exit = True
            elif not run_continuous and run_loops == 0:
                # Single pass mode (default)
                should_exit = True
            else:
                # Continuous mode: refresh events for next loop
                events = self.analyzer.fetch_active_markets(limit=5)
                time.sleep(2)

        # Final Report & Save
        self.save_logs()
        print("\n" + "="*50)
        print("   STUDY COMPLETE: PERFORMANCE REPORT   ")
        print("="*50)
        print(f"Final Virtual Balance: ${self.balance:.2f}")
        print(f"Trades Executed: {len(self.trades)}")
        print(f"Logs Saved to: {self.demo_log}")
        print("="*50 + "\n")

if __name__ == "__main__":
    from typing import Dict, Any # Ensure type hints are available
    demo = DemoRunner(initial_balance=1000.0)
    demo.run_market_study_session()

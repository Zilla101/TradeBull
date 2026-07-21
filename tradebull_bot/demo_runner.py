"""
Paper-trading session using PositionManager + book filters + SQLite.
"""

import json
import os
import time
from typing import Dict, Any

from market_analyzer import MarketAnalyzer, kelly_fraction
from position_manager import PositionManager
from sqlite_store import get_store
from config import config
from resolution_feed import get_resolution_feed


class DemoRunner:
    """Paper loop: study markets, open positions, mark, exit, resolve."""

    def __init__(self, initial_balance: float = None):
        bal = (
            initial_balance
            if initial_balance is not None
            else config.DEMO_INITIAL_BALANCE
        )
        self.analyzer = MarketAnalyzer()
        self.positions = PositionManager(paper=True, initial_balance=bal)
        self.store = get_store()
        self.resolution = get_resolution_feed()
        self.demo_log = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "dashboard", "data.json"
        )
        self.studies = []

    def save_logs(self, candles=None, focus_title=None):
        s = self.positions.summary()
        # Enrich trades with P&L $ for the ledger
        history = []
        for t in self.positions.positions:
            row = dict(t)
            stake = float(row.get("amount") or 0)
            pnl_pct = float(row.get("pnl") or 0)
            pnl_usd = stake * (pnl_pct / 100.0)
            row["pnl_usd"] = round(pnl_usd, 4)
            row["stake"] = round(stake, 2)
            row["value"] = round(stake + pnl_usd, 4)
            if row.get("status") == "CLOSED":
                row["result"] = "WON" if pnl_usd > 0.005 else ("LOST" if pnl_usd < -0.005 else "FLAT")
            else:
                row["result"] = "OPEN"
            history.append(row)

        # Prefer candles from latest open trade study points
        if not candles:
            for t in reversed(history):
                pts = t.get("study_points") or t.get("candles")
                if pts and len(pts) >= 3:
                    candles = self._to_ohlc(pts)
                    focus_title = t.get("title")
                    break

        payload = {
            "summary": {
                "initial_capital": s["initial"],
                "current_balance": s["cash"],
                "equity": s["equity"],
                "realized_pnl": s["realized_pnl"],
                "active_trades": s["open"],
                "total_trades": s["total"],
                "studies": len(self.studies),
                "staked_open": round(
                    sum(float(t.get("amount") or 0) for t in history if t.get("status") == "OPEN"),
                    2,
                ),
                "unrealized_pnl": round(
                    sum(float(t.get("pnl_usd") or 0) for t in history if t.get("status") == "OPEN"),
                    2,
                ),
            },
            "history": history,
            "studies": self.studies[-80:],
            "candles": candles or [],
            "focus_title": focus_title,
            "store": self.store.summary(),
        }
        os.makedirs(os.path.dirname(self.demo_log), exist_ok=True)
        with open(self.demo_log, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, default=str)

    @staticmethod
    def _to_ohlc(points):
        """Convert close series to OHLC candles for the dashboard."""
        out = []
        prev = None
        for i, p in enumerate(points):
            if isinstance(p, (int, float)):
                c = float(p)
                t = i + 1
            else:
                c = float(p.get("c") or p.get("p") or p.get("close") or 0.5)
                t = int(p.get("t") or i + 1)
            o = prev if prev is not None else c
            h = max(o, c)
            l = min(o, c)
            # slight wick for visibility when flat
            if abs(h - l) < 1e-6:
                h = min(0.999, c + 0.002)
                l = max(0.001, c - 0.002)
            out.append({"t": t, "o": round(o, 4), "h": round(h, 4), "l": round(l, 4), "c": round(c, 4)})
            prev = c
        return out

    def simulate_trade(self, decision: Dict[str, Any]):
        """Kelly size + open via PositionManager."""
        side = decision.get("decision")
        if side not in ("BUY_YES", "BUY_NO", "ARB_BOTH"):
            return

        est_p = float(decision.get("estimated_p") or 0.0)
        bucket = str(decision.get("accuracy_bucket") or "")
        if config.PRECISION_MODE:
            allowed = ("arb", "p90", "p90_favorite", "p85")
            if bucket not in allowed and est_p < config.TARGET_ACCURACY:
                print(
                    f"   [PRECISION] skip p={est_p:.0%} bucket={bucket}"
                )
                return

        kelly = float(decision.get("kelly_bet_fraction") or 0.0)
        if kelly <= 0:
            entry = float(decision.get("entry_price") or 0.5)
            b = max((1.0 / max(entry, 0.01)) - 1.0, 0.01)
            kelly = kelly_fraction(est_p if est_p > 0 else 0.5, b=b)
        if kelly < config.MIN_KELLY_FRACTION and side != "ARB_BOTH":
            print(f"   [AVOID] kelly {kelly:.2%}")
            return

        risk = float(decision.get("resolution_risk") or 0)
        if risk > config.RESOLUTION_DISPUTE_FRICTION_THRESHOLD:
            kelly *= 1.0 - config.POSITION_DOWNSCALE_PCT

        equity = self.positions.equity()
        amount = min(kelly * equity, config.MAX_TRADE_AMOUNT_USD, self.positions.balance)
        amount = max(0.0, round(amount, 2))
        if amount < 1.0:
            print(f"   [!] size ${amount:.2f}")
            return

        pos = self.positions.open_from_analysis(decision, amount)
        if pos is not None:
            pos["study_points"] = decision.get("study_points") or decision.get("history") or []
            pos["candles"] = decision.get("candles") or []
            pos["title"] = decision.get("title") or pos.get("title")
        self.save_logs(
            candles=decision.get("candles"),
            focus_title=decision.get("title"),
        )
        return pos

    def run_market_study_session(self):
        print("\n" + "=" * 50)
        print("   TRADEBULL PAPER SESSION")
        print("=" * 50)
        s = self.positions.summary()
        print(f"[*] Cash ${s['cash']:.2f} | Equity ${s['equity']:.2f} | Open {s['open']}")
        print(
            f"[*] precision={config.PRECISION_MODE} book_filter={config.REQUIRE_BOOK_FILTER} "
            f"min_hours={config.MIN_HOURS_TO_RESOLVE}"
        )

        # maintenance
        tick = self.positions.tick()
        print(
            f"[*] tick settled={tick['settled']} exits={tick['closed']} "
            f"open={tick['open']}"
        )

        try:
            bf = self.resolution.backfill_quant_log()
            if bf.get("updated"):
                print(f"[*] accuracy backfill {bf['updated']}")
            sc = self.resolution.score_log()
            if sc.get("n_scored", 0) > 0:
                print(
                    f"[*] HIT-RATE {sc['hit_rate']:.1%} Brier {sc['brier_mean']:.3f} "
                    f"n={sc['n_scored']} pass90={sc.get('pass_90')}"
                )
        except Exception as e:
            print(f"[*] score skip: {e}")

        deep = int(getattr(config, "SCAN_DEEP_LIMIT", 40) or 40)
        print(f"[*] Scanning Polymarket universe → deep-analyze top {deep}")
        events = self.analyzer.fetch_active_markets(limit=deep)
        if not events:
            print("[ERROR] No markets")
            self.save_logs()
            return

        print(f"[*] Deep analysis on {len(events)} ranked markets…")
        for event in events:
            title = (event.get("title") or "Unknown")[:60]
            print(f"\n[STUDYING] {title}...")
            analysis = self.analyzer.analyze_market_gap(event)
            if not isinstance(analysis, dict):
                continue

            side = analysis.get("decision", "AVOID")
            conf = float(analysis.get("confidence") or 0)
            entry = float(analysis.get("entry_price") or 0)
            reason = str(analysis.get("reason") or "")[:120]
            print(f"   [ANALYSIS] {side} conf={conf*100:.1f}% entry={entry:.3f}")
            print(f"   [LOG] {reason}")

            self.studies.append(
                {
                    "timestamp": time.strftime("%H:%M:%S"),
                    "title": title,
                    "side": side,
                    "confidence": conf,
                    "reason": reason,
                    "entry_price": entry,
                    "bucket": analysis.get("accuracy_bucket"),
                    "grade": analysis.get("action_grade"),
                    "ai_thesis": analysis.get("ai_thesis"),
                    "status": "STUDY",
                }
            )

            # mark matching opens
            mid = analysis.get("market_id")
            for p in self.positions.open_positions():
                if p.get("market_id") == mid:
                    self.positions.mark_position(
                        p,
                        live_yes=analysis.get("yes_price"),
                        live_no=analysis.get("no_price"),
                    )

            # Attach OHLC for charts onto analysis / opens
            study = analysis.get("study") or {}
            hist_pts = study.get("history_7d") or analysis.get("history") or []
            ohlc = self._to_ohlc(hist_pts) if hist_pts else []
            analysis["candles"] = ohlc
            analysis["study_points"] = hist_pts

            if side in ("BUY_YES", "BUY_NO", "ARB_BOTH"):
                pos = self.simulate_trade(analysis)
                if pos is not None:
                    # keep candles on the position for chart focus
                    for p in self.positions.positions:
                        if p is pos or (
                            p.get("market_id") == analysis.get("market_id")
                            and p.get("status") == "OPEN"
                        ):
                            p["study_points"] = hist_pts
                            p["candles"] = ohlc
                            p["title"] = analysis.get("title") or title
            else:
                print("   [HOLD]")

            self.save_logs(candles=ohlc, focus_title=title)
            time.sleep(0.25)

        self.positions.apply_exits()
        self.save_logs()
        s = self.positions.summary()
        print("\n" + "=" * 50)
        print("   SESSION REPORT")
        print("=" * 50)
        print(f"Cash ${s['cash']:.2f} | Equity ${s['equity']:.2f}")
        print(f"Open {s['open']} | Total entries {s['total']} | Realized ${s['realized_pnl']:.2f}")
        print(f"SQLite: {self.store.summary()}")
        print(f"Dashboard: {self.demo_log}")
        print("=" * 50 + "\n")


if __name__ == "__main__":
    DemoRunner().run_market_study_session()

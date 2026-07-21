"""
Position manager: open exposure, exits (stop/trail/TP), resolution settle,
time-to-resolve gates, duplicate/event-family blocks.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from config import config
from orderbook import get_orderbook
from resolution_feed import get_resolution_feed
from sqlite_store import get_store


class PositionManager:
    def __init__(self, paper: bool = True, initial_balance: float = None):
        self.paper = paper
        self.balance = float(
            initial_balance
            if initial_balance is not None
            else config.DEMO_INITIAL_BALANCE
        )
        self.initial_capital = self.balance
        self.positions: List[Dict[str, Any]] = []
        self.realized_pnl = 0.0
        self.session_start = time.time()
        self.session_start_balance = self.balance
        self.ob = get_orderbook()
        self.resolution = get_resolution_feed()
        self.store = get_store()
        self.stop_loss_pct = config.STOP_LOSS_PCT
        self.trailing_stop_pct = config.TRAILING_STOP_PCT
        self.take_profit_pct = config.TAKE_PROFIT_PCT
        self.min_hours_to_resolve = float(
            getattr(config, "MIN_HOURS_TO_RESOLVE", 2.0) or 2.0
        )

    # ── queries ──────────────────────────────────────────────────────────────

    def open_positions(self) -> List[Dict[str, Any]]:
        return [p for p in self.positions if p.get("status") == "OPEN"]

    def has_exposure(self, market_id: str, side: Optional[str] = None) -> bool:
        for p in self.open_positions():
            if str(p.get("market_id")) != str(market_id):
                continue
            if side is None or p.get("side") == side:
                return True
            # ARB_BOTH blocks directional on same market
            if p.get("side") == "ARB_BOTH" or side == "ARB_BOTH":
                return True
        return False

    def can_open(self, analysis: Dict[str, Any]) -> tuple[bool, str]:
        if len(self.open_positions()) >= config.MAX_OPEN_POSITIONS:
            return False, f"max open positions ({config.MAX_OPEN_POSITIONS})"
        if self._daily_loss_breached():
            return False, f"daily loss limit {config.MAX_DAILY_LOSS_PCT}%"
        mid = str(analysis.get("market_id") or "")
        side = analysis.get("decision")
        if mid and self.has_exposure(mid, side):
            return False, f"already exposed {side} on {mid[:16]}"
        # time-to-resolve (skip for multi-leg arb)
        if side != "ARB_BOTH":
            end = analysis.get("end_date") or analysis.get("endDate")
            if end and not self.ob.hours_left_ok(str(end), self.min_hours_to_resolve):
                return False, f"too close to resolve (<{self.min_hours_to_resolve}h)"
        return True, "ok"

    def _daily_loss_breached(self) -> bool:
        equity = self.equity()
        loss_pct = (
            (self.session_start_balance - equity) / max(self.session_start_balance, 1e-9)
        ) * 100
        return loss_pct >= config.MAX_DAILY_LOSS_PCT

    def equity(self) -> float:
        eq = self.balance
        for p in self.open_positions():
            amt = float(p.get("amount") or 0)
            pnl = float(p.get("pnl") or 0)
            if p.get("side") == "ARB_BOTH":
                # mark at cost until resolve
                eq += amt
            else:
                eq += amt * (1 + pnl / 100.0)
        return round(eq, 2)

    # ── open ─────────────────────────────────────────────────────────────────

    def open_from_analysis(
        self, analysis: Dict[str, Any], amount: float
    ) -> Optional[Dict[str, Any]]:
        ok, why = self.can_open(analysis)
        if not ok:
            print(f"   [POS] block entry: {why}")
            return None
        if amount < 1.0 or amount > self.balance:
            print(f"   [POS] bad size ${amount:.2f} cash=${self.balance:.2f}")
            return None

        side = analysis.get("decision")
        entry = float(analysis.get("entry_price") or 0.5)
        pos = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "market_id": analysis.get("market_id"),
            "title": (analysis.get("title") or analysis.get("reason") or "")[:80],
            "side": side,
            "amount": round(amount, 2),
            "entry_price": round(entry, 4),
            "current_price": round(entry, 4),
            "kelly_fraction": float(analysis.get("kelly_bet_fraction") or 0),
            "confidence": float(analysis.get("estimated_p") or analysis.get("confidence") or 0),
            "yes_token_id": analysis.get("yes_token_id"),
            "no_token_id": analysis.get("no_token_id"),
            "yes_price": analysis.get("yes_price"),
            "no_price": analysis.get("no_price"),
            "accuracy_bucket": analysis.get("accuracy_bucket"),
            "reason": analysis.get("reason"),
            "end_date": analysis.get("end_date"),
            "pnl": 0.0,
            "peak_pnl": 0.0,
            "status": "OPEN",
            "paper": self.paper,
        }
        if side == "ARB_BOTH":
            pos["arb_lock_profit_pct"] = float(
                analysis.get("arb_lock_profit_pct") or 0
            )
            pos["yes_entry"] = float(analysis.get("yes_price") or 0)
            pos["no_entry"] = float(analysis.get("no_price") or 0)
            pos["legs"] = analysis.get("legs")

        self.balance = round(self.balance - amount, 2)
        self.positions.append(pos)
        self.store.log_trade(pos)
        self.store.log_event("open", f"{side} ${amount:.2f}", pos)
        print(
            f"   [POS OPEN] {side} ${amount:.2f} @ {entry:.3f} | cash ${self.balance:.2f}"
        )
        return pos

    # ── mark / exit ──────────────────────────────────────────────────────────

    def mark_position(
        self,
        pos: Dict[str, Any],
        live_yes: Optional[float] = None,
        live_no: Optional[float] = None,
    ) -> None:
        if pos.get("status") != "OPEN":
            return
        if pos.get("side") == "ARB_BOTH":
            y = live_yes if live_yes is not None else pos.get("yes_entry")
            n = live_no if live_no is not None else pos.get("no_entry")
            if y is not None and n is not None:
                pos["current_price"] = float(y) + float(n)
            return
        if pos.get("side") == "BUY_YES" and live_yes is not None:
            pos["current_price"] = float(live_yes)
        elif pos.get("side") == "BUY_NO" and live_no is not None:
            pos["current_price"] = float(live_no)

    def mark_from_book(self, pos: Dict[str, Any]) -> None:
        """Refresh marks via order book mid when live prices not provided."""
        if pos.get("status") != "OPEN":
            return
        if pos.get("side") == "ARB_BOTH":
            yt, nt = pos.get("yes_token_id"), pos.get("no_token_id")
            if yt and nt:
                yb = self.ob.fetch(str(yt))
                nb = self.ob.fetch(str(nt))
                if yb.mid and nb.mid:
                    pos["current_price"] = yb.mid + nb.mid
                    pos["yes_mark"] = yb.mid
                    pos["no_mark"] = nb.mid
            return
        token = (
            pos.get("yes_token_id")
            if pos.get("side") == "BUY_YES"
            else pos.get("no_token_id")
        )
        if not token:
            return
        snap = self.ob.fetch(str(token))
        if snap.mid > 0:
            pos["current_price"] = snap.mid

    def apply_exits(self) -> List[Dict[str, Any]]:
        """Stop / trail / take-profit. Returns closed positions this tick."""
        closed = []
        for pos in list(self.positions):
            if pos.get("status") != "OPEN":
                continue
            if pos.get("side") == "ARB_BOTH":
                continue  # hold to resolve

            entry = float(pos.get("entry_price") or 0.5) or 0.0001
            current = float(pos.get("current_price") or entry)
            pnl = ((current - entry) / entry) * 100
            pos["pnl"] = round(pnl, 4)
            peak = float(pos.get("peak_pnl") or pnl)
            if pnl > peak:
                peak = pnl
            pos["peak_pnl"] = round(peak, 4)

            if pnl <= -self.stop_loss_pct:
                self._close(pos, f"STOP-LOSS {pnl:.2f}%")
                closed.append(pos)
            elif peak > self.trailing_stop_pct and (peak - pnl) >= self.trailing_stop_pct:
                self._close(pos, f"TRAIL-STOP peak {peak:.2f}% → {pnl:.2f}%")
                closed.append(pos)
            elif pnl >= self.take_profit_pct:
                self._close(pos, f"TAKE-PROFIT {pnl:.2f}%")
                closed.append(pos)
        return closed

    def settle_resolved(self) -> List[Dict[str, Any]]:
        events = self.resolution.settle_paper_trades(self.positions)
        for t in events:
            if t.get("_settled_paid"):
                continue
            amount = float(t.get("amount") or 0)
            if t.get("side") == "ARB_BOTH":
                lock = float(t.get("arb_lock_profit_pct") or 0)
                returned = amount * (1 + lock / 100.0)
                t["pnl"] = lock
            else:
                pnl = float(t.get("pnl") or 0)
                returned = amount * (1 + pnl / 100.0)
            self.balance = round(self.balance + returned, 2)
            self.realized_pnl = round(self.realized_pnl + (returned - amount), 2)
            t["_settled_paid"] = True
            self.store.update_trade_status(
                str(t.get("market_id")),
                str(t.get("side")),
                "CLOSED",
                float(t.get("pnl") or 0),
                str(t.get("reason") or "resolved"),
            )
            self.store.log_event("resolve", t.get("reason") or "resolved", t)
            print(f"   [RESOLVE] {t.get('side')} {t.get('reason', '')[:70]}")
        return events

    def _close(self, pos: Dict[str, Any], reason: str) -> None:
        pnl = float(pos.get("pnl") or 0)
        amount = float(pos.get("amount") or 0)
        returned = amount * (1 + pnl / 100.0)
        self.balance = round(self.balance + returned, 2)
        self.realized_pnl = round(self.realized_pnl + (returned - amount), 2)
        pos["status"] = "CLOSED"
        pos["reason"] = reason
        pos["exit_balance_add"] = round(returned, 2)
        self.store.update_trade_status(
            str(pos.get("market_id")),
            str(pos.get("side")),
            "CLOSED",
            pnl,
            reason,
        )
        self.store.log_event("close", reason, pos)
        print(f"   [POS CLOSE] {reason} → cash ${self.balance:.2f}")

    def tick(self) -> Dict[str, Any]:
        """Full maintenance cycle: settle → mark books → exits."""
        settled = self.settle_resolved()
        for pos in self.open_positions():
            self.mark_from_book(pos)
        closed = self.apply_exits()
        return {
            "settled": len(settled),
            "closed": len(closed),
            "open": len(self.open_positions()),
            "cash": self.balance,
            "equity": self.equity(),
            "realized_pnl": self.realized_pnl,
        }

    def summary(self) -> Dict[str, Any]:
        return {
            "cash": self.balance,
            "equity": self.equity(),
            "open": len(self.open_positions()),
            "total": len(self.positions),
            "realized_pnl": self.realized_pnl,
            "initial": self.initial_capital,
        }

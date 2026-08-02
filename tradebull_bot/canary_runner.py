"""
Phase I — Tiny live canary with strict capital caps.

Default is DRY-RUN (shadow gateway only). Live posts require ALL of:
  1. CANARY_ENABLED=true
  2. CANARY_ARM=ARMED
  3. CLI flag --live
  4. Shadow gates pass (unless GATE_ALLOW_FAIL_OVERRIDE — not recommended)
  5. CLOB V2 client authenticates
  6. At least one CANARY_TOKEN_IDS entry

Hard caps (config):
  - max session notional, max order notional, max quote size
  - max open orders, max cycles, max session minutes
  - session loss halt
  - post-only maker quotes only by default
  - dead-man cancel on faults

Usage:
  python canary_runner.py                  # dry-run
  python canary_runner.py --check-gates    # gates only
  python canary_runner.py --live           # only if fully armed
"""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from config import config
from dead_man_switch import DeadManSwitch
from execution_gateway import ExecutionGateway
from inventory_manager import InventoryManager, wire_quote_with_inventory
from local_order_book import LocalOrderBook
from quote_engine import QuoteEngine
from shadow_gates import evaluate_shadow_gates, format_gate_report
from shadow_store import LatencySample, get_shadow_store

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [canary] %(levelname)s %(message)s",
)
logger = logging.getLogger("tradebull.canary")


@dataclass
class CanarySession:
    dry_run: bool = True
    started_at: float = field(default_factory=time.time)
    cycles: int = 0
    session_notional: float = 0.0
    session_pnl: float = 0.0
    quotes_posted: int = 0
    halted: bool = False
    halt_reason: str = ""
    events: List[dict] = field(default_factory=list)

    def remaining_notional_budget(self) -> float:
        return max(0.0, config.CANARY_MAX_SESSION_NOTIONAL_USD - self.session_notional)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "dry_run": self.dry_run,
            "cycles": self.cycles,
            "session_notional": self.session_notional,
            "session_pnl": self.session_pnl,
            "quotes_posted": self.quotes_posted,
            "halted": self.halted,
            "halt_reason": self.halt_reason,
            "elapsed_s": time.time() - self.started_at,
            "events_tail": self.events[-20:],
        }


class LiveCanary:
    """
    One-market (or few-token) canary quoter with multiple safety layers.
    """

    def __init__(
        self,
        *,
        dry_run: bool = True,
        token_ids: Optional[List[str]] = None,
        market_id: Optional[str] = None,
        skip_gate_check: bool = False,
        clob_client: Any = None,
        gateway: Optional[ExecutionGateway] = None,
        store: Any = None,
    ):
        self.dry_run = bool(dry_run)
        self.token_ids = list(token_ids or config.CANARY_TOKEN_IDS)
        self.market_id = market_id or config.CANARY_MARKET_ID
        self.skip_gate_check = skip_gate_check
        self.store = store or get_shadow_store()
        self.session = CanarySession(dry_run=self.dry_run)
        self._stop = False

        mode = "shadow" if self.dry_run else "live"
        self.client = clob_client
        if not self.dry_run and self.client is None:
            from clob_v2_client import create_clob_client

            self.client = create_clob_client(require_auth=True)

        self.gateway = gateway or ExecutionGateway(
            mode=mode,
            client=self.client,
            shadow_store=self.store,
            max_batch=min(15, config.EXEC_MAX_BATCH_SIZE),
        )
        self.dead_man = DeadManSwitch(self.gateway, cooldown_s=0)
        self.inventory = InventoryManager(
            equity_usd=min(
                config.ACCOUNT_EQUITY_ESTIMATE_USD,
                config.CANARY_MAX_SESSION_NOTIONAL_USD * 4,
            ),
            shadow_store=self.store,
            mode=mode,
        )
        self.engine = QuoteEngine(
            quote_size=min(config.AS_QUOTE_SIZE, config.CANARY_MAX_QUOTE_SIZE),
            max_inventory=min(config.AS_MAX_INVENTORY, config.CANARY_MAX_QUOTE_SIZE * 5),
        )

        signal.signal(signal.SIGINT, self._on_signal)
        try:
            signal.signal(signal.SIGTERM, self._on_signal)
        except Exception:
            pass

    def _on_signal(self, *_args):
        logger.warning("Signal received — stopping canary and cancel_all")
        self._stop = True
        self.halt("signal")

    # ── arming / preflight ───────────────────────────────────────────────

    @staticmethod
    def live_arm_status() -> Dict[str, Any]:
        checks = {
            "CANARY_ENABLED": bool(config.CANARY_ENABLED),
            "CANARY_ARM_ARMED": config.CANARY_ARM == "ARMED",
            "EXEC_LIVE_ENABLED": bool(config.EXEC_LIVE_ENABLED),
            "has_private_key": bool(config.WEB3_PRIVATE_KEY),
            "has_api_creds": bool(
                config.POLYMARKET_API_KEY
                and config.POLYMARKET_API_SECRET
                and config.POLYMARKET_API_PASSPHRASE
            ),
            "has_token_ids": bool(config.CANARY_TOKEN_IDS),
        }
        checks["all_env_ok"] = all(checks.values())
        return checks

    def preflight(self) -> Dict[str, Any]:
        report = {
            "dry_run": self.dry_run,
            "token_ids": self.token_ids,
            "arm": self.live_arm_status(),
            "gates": None,
            "ok": False,
            "reason": "",
        }

        if not self.token_ids:
            # dry-run can still exercise with a synthetic book
            if not self.dry_run:
                report["reason"] = "no_CANARY_TOKEN_IDS"
                return report

        if not self.dry_run:
            arm = report["arm"]
            if not arm["all_env_ok"]:
                failed = [k for k, v in arm.items() if k != "all_env_ok" and not v]
                report["reason"] = "not_armed:" + ",".join(failed)
                return report
            if self.client is None:
                report["reason"] = "clob_client_unavailable"
                return report

        if config.CANARY_REQUIRE_SHADOW_GATES and not self.skip_gate_check:
            gates = evaluate_shadow_gates()
            report["gates"] = gates.as_dict()
            if not gates.passed:
                report["reason"] = gates.reason
                return report
            if gates.override_used and not self.dry_run:
                # Never allow live with override unless GATE_ALLOW_FAIL_OVERRIDE + CANARY_ARM
                logger.warning("Gates passed only via OVERRIDE — live canary blocked")
                report["reason"] = "live_blocked_on_gate_override"
                return report
        else:
            report["gates"] = {"passed": True, "reason": "skipped"}

        report["ok"] = True
        report["reason"] = "preflight_ok"
        return report

    # ── book fetch ───────────────────────────────────────────────────────

    def fetch_book(self, token_id: str) -> Optional[LocalOrderBook]:
        if self.client is not None:
            try:
                summary = self.client.get_order_book(str(token_id))
                return LocalOrderBook.from_clob_summary(
                    token_id, summary, market_id=self.market_id
                )
            except Exception as exc:
                logger.warning("REST book fetch failed for %s: %s", token_id[:12], exc)

        if self.dry_run:
            # Synthetic mid book for dry-run without network
            book = LocalOrderBook(token_id, market_id=self.market_id)
            book.apply_snapshot(
                [[0.44, 100], [0.43, 50]],
                [[0.46, 90], [0.47, 40]],
                sequence=int(time.time()) % 10_000,
            )
            return book
        return None

    # ── sizing caps ──────────────────────────────────────────────────────

    def _cap_sizes(self, bid: float, ask: float, size_bid: float, size_ask: float):
        budget = self.session.remaining_notional_budget()
        max_order = config.CANARY_MAX_ORDER_NOTIONAL_USD
        max_shares = config.CANARY_MAX_QUOTE_SIZE

        def cap(side_size: float, px: float) -> float:
            if side_size <= 0 or px <= 0:
                return 0.0
            s = min(side_size, max_shares)
            if px > 0:
                s = min(s, max_order / px, budget / px if budget > 0 else 0.0)
            return max(0.0, s)

        return cap(size_bid, bid), cap(size_ask, ask)

    # ── cycle ────────────────────────────────────────────────────────────

    def run_cycle(self, token_id: str) -> Dict[str, Any]:
        if self.session.halted or self._stop:
            return {"skipped": True, "reason": self.session.halt_reason or "stopped"}

        # Session limits
        elapsed_min = (time.time() - self.session.started_at) / 60.0
        if elapsed_min >= config.CANARY_MAX_SESSION_MINUTES:
            self.halt("max_session_minutes")
            return {"skipped": True, "reason": "max_session_minutes"}
        if self.session.cycles >= config.CANARY_MAX_CYCLES:
            self.halt("max_cycles")
            return {"skipped": True, "reason": "max_cycles"}
        if self.session.session_pnl <= -abs(config.CANARY_SESSION_LOSS_HALT_USD):
            self.halt("session_loss_halt")
            return {"skipped": True, "reason": "session_loss_halt"}
        if self.dead_man.is_tripped():
            self.halt("dead_man")
            return {"skipped": True, "reason": "dead_man"}

        open_n = len(self.gateway.open_orders())
        if open_n > config.CANARY_MAX_OPEN_ORDERS:
            logger.info("Open orders %s > cap — cancel_all then continue", open_n)
            self.gateway.cancel_all(reason="canary_open_cap")

        book = self.fetch_book(token_id)
        if book is None or book.top().mid is None:
            return {"skipped": True, "reason": "no_book"}

        self.inventory.ensure_market(
            self.market_id, yes_token_id=token_id
        )
        top = book.top()
        self.inventory.set_marks(self.market_id, mark_yes=top.mid)

        quote = wire_quote_with_inventory(
            self.engine,
            self.inventory,
            book,
            self.market_id,
            equity_usd=config.CANARY_MAX_SESSION_NOTIONAL_USD,
            time_to_resolution_hours=config.AS_HORIZON_HOURS,
        )
        if quote is None:
            return {"skipped": True, "reason": "no_quote"}

        sb, sa = self._cap_sizes(quote.bid, quote.ask, quote.size_bid, quote.size_ask)
        quote.size_bid, quote.size_ask = sb, sa

        if sb <= 0 and sa <= 0:
            return {"skipped": True, "reason": "zero_size_after_caps", "quote": quote.as_dict()}

        t0 = time.time()
        batch = self.gateway.replace_two_sided(
            token_id=token_id,
            bid=quote.bid,
            ask=quote.ask,
            size_bid=sb,
            size_ask=sa,
            market_id=self.market_id,
            cancel_existing=True,
            post_only=config.CANARY_POST_ONLY,
            meta={"canary": True, "dry_run": self.dry_run, "quote": quote.as_dict()},
        )
        latency_ms = (time.time() - t0) * 1000

        notional = sb * quote.bid + sa * quote.ask
        self.session.session_notional += notional
        self.session.quotes_posted += sum(
            1 for r in batch.results if r.status.value in ("ok", "shadow")
        )
        self.session.cycles += 1
        self.dead_man.touch_heartbeat()

        try:
            self.store.insert_latency_event(
                stage="canary_cycle",
                market_id=self.market_id,
                token_id=token_id,
                sample=LatencySample(
                    t_md_rx_ms=0,
                    t_process_ms=5,
                    t_decision_ms=10,
                    t_submit_ms=latency_ms,
                ),
                meta={"dry_run": self.dry_run, "notional": notional},
            )
            self.store.insert_market_snapshot(
                token_id=token_id,
                market_id=self.market_id,
                best_bid=top.best_bid,
                best_ask=top.best_ask,
                mid=top.mid,
                spread=top.spread,
                bid_depth=top.bid_depth,
                ask_depth=top.ask_depth,
                imbalance=top.imbalance,
                source="canary",
            )
        except Exception:
            pass

        event = {
            "cycle": self.session.cycles,
            "token_id": token_id[:16],
            "bid": quote.bid,
            "ask": quote.ask,
            "size_bid": sb,
            "size_ask": sa,
            "notional": notional,
            "latency_ms": latency_ms,
            "batch_ok": batch.ok,
            "dry_run": self.dry_run,
        }
        self.session.events.append(event)
        logger.info(
            "cycle=%s %s bid=%.3f ask=%.3f sb=%.2f sa=%.2f notional=$%.2f dry=%s ok=%s",
            self.session.cycles,
            token_id[:12],
            quote.bid,
            quote.ask,
            sb,
            sa,
            notional,
            self.dry_run,
            batch.ok,
        )
        return {"event": event, "batch": batch.as_dict(), "quote": quote.as_dict()}

    def halt(self, reason: str) -> None:
        if self.session.halted:
            return
        self.session.halted = True
        self.session.halt_reason = reason
        logger.error("CANARY HALT: %s — cancel_all", reason)
        try:
            self.gateway.cancel_all(reason=f"canary_halt:{reason}")
        except Exception as exc:
            logger.exception("cancel_all failed: %s", exc)
        try:
            self.dead_man.trip(f"canary_halt:{reason}")
        except Exception:
            pass

    def run(self, cycles: Optional[int] = None) -> CanarySession:
        pre = self.preflight()
        logger.info("Preflight: %s", pre.get("reason"))
        if pre.get("gates"):
            # pretty print if GateReport-like dict
            g = pre["gates"]
            if isinstance(g, dict) and "results" in g:
                from shadow_gates import GateReport, GateResult

                # already dict from as_dict
                logger.info(
                    "Gates passed=%s reason=%s failed=%s",
                    g.get("passed"),
                    g.get("reason"),
                    g.get("failed"),
                )
        if not pre["ok"]:
            self.session.halted = True
            self.session.halt_reason = pre["reason"]
            logger.error("Canary aborted: %s", pre["reason"])
            return self.session

        max_cycles = cycles if cycles is not None else config.CANARY_MAX_CYCLES
        tokens = self.token_ids or ["dry-run-synthetic"]
        logger.info(
            "Starting canary dry_run=%s tokens=%s max_cycles=%s caps: session=$%s order=$%s",
            self.dry_run,
            [t[:12] for t in tokens],
            max_cycles,
            config.CANARY_MAX_SESSION_NOTIONAL_USD,
            config.CANARY_MAX_ORDER_NOTIONAL_USD,
        )

        while (
            not self._stop
            and not self.session.halted
            and self.session.cycles < max_cycles
        ):
            for tid in tokens:
                if self._stop or self.session.halted:
                    break
                if self.session.cycles >= max_cycles:
                    break
                self.run_cycle(tid)
            if self._stop or self.session.halted:
                break
            if self.session.cycles < max_cycles:
                time.sleep(max(1.0, config.CANARY_CYCLE_SECONDS))

        # Final cleanup
        try:
            self.gateway.cancel_all(reason="canary_session_end")
        except Exception:
            pass
        try:
            self.store.rollup_daily()
        except Exception:
            pass

        logger.info("Canary session ended: %s", self.session.as_dict())
        return self.session


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="TradeBull Phase I live canary (default dry-run)")
    p.add_argument("--live", action="store_true", help="Attempt live posts (requires full arm)")
    p.add_argument("--check-gates", action="store_true", help="Print gate report and exit")
    p.add_argument("--cycles", type=int, default=None, help="Override max cycles")
    p.add_argument(
        "--token",
        action="append",
        dest="tokens",
        help="Token id (repeatable). Overrides CANARY_TOKEN_IDS",
    )
    p.add_argument(
        "--skip-gates",
        action="store_true",
        help="Skip gate check (dry-run only; ignored for --live)",
    )
    p.add_argument("--arm-status", action="store_true", help="Print live arm checklist")
    args = p.parse_args(argv)

    if args.arm_status:
        print(LiveCanary.live_arm_status())
        return 0

    if args.check_gates:
        report = evaluate_shadow_gates()
        print(format_gate_report(report))
        return 0 if report.passed else 2

    dry_run = not args.live
    if args.live:
        # Extra confirmation surface
        arm = LiveCanary.live_arm_status()
        print("Live arm checklist:", arm)
        if not arm["all_env_ok"]:
            print(
                "Refusing --live: set CANARY_ENABLED=true, CANARY_ARM=ARMED, "
                "credentials, CANARY_TOKEN_IDS, EXEC_LIVE_ENABLED=true"
            )
            return 3
        if args.skip_gates:
            print("Refusing --live with --skip-gates")
            return 3

    canary = LiveCanary(
        dry_run=dry_run,
        token_ids=args.tokens,
        skip_gate_check=bool(args.skip_gates) and dry_run,
    )
    session = canary.run(cycles=args.cycles)
    print(session.as_dict())
    return 0 if not session.halted or session.halt_reason in (
        "max_cycles",
        "max_session_minutes",
        "canary_session_end",
        "",
    ) else 1


if __name__ == "__main__":
    sys.exit(main())

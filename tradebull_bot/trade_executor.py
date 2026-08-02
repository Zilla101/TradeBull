import time
from collections import deque
from config import config
from clob_v2_client import (
    CLOB_V2_AVAILABLE,
    OrderType,
    client_status,
    create_clob_client,
    place_market_buy,
)


class TradeExecutor:
    def __init__(self):
        # Prefer explicit BOT_EXECUTION_MODE; fall back to legacy TRADE_ALLOCATION_MODE.
        mode = (config.BOT_EXECUTION_MODE or config.TRADE_ALLOCATION_MODE or "shadow").lower()
        if mode in ("auto", "live"):
            mode = "live"
        elif mode not in ("shadow", "manual", "live"):
            mode = "shadow"
        self.mode = mode
        self.client = None
        self._last_trade_at = 0.0
        self._consecutive_failures = 0

        # ── Lobstar safeguard: daily loss tracking ────────────────────────
        self._session_start_equity = config.ACCOUNT_EQUITY_ESTIMATE_USD
        self._session_realized_pnl = 0.0
        self._daily_loss_breached = False

        # ── Alpha Arena safeguard: rate limiter ───────────────────────────
        self._trade_timestamps = deque(maxlen=config.MAX_TRADES_PER_HOUR)

        # ── Conflict detector: track recent signals ───────────────────────
        self._recent_signals = {}  # market_id -> last decision

        status = client_status()
        if not CLOB_V2_AVAILABLE:
            print(f"[WARN] CLOB V2 SDK missing ({status.reason}). Live trading disabled.")
        elif self.mode == "live" and status.ready:
            self.client = create_clob_client(require_auth=True)
            if self.client:
                print(
                    f"[+] TradeExecutor CLOB V2 ready | host={config.CLOB_HOST} "
                    f"| chain={config.CLOB_CHAIN_ID} | collateral={config.CLOB_COLLATERAL}"
                )
            else:
                print("[ERROR] Failed to init CLOB V2 client — falling back to non-live modes.")
        else:
            print(
                f"[*] TradeExecutor mode={self.mode} | CLOB V2 available={status.available} "
                f"| auth_ready={status.ready} ({status.reason})"
            )

    # ── Dynamic equity tracking ──────────────────────────────────────────

    def current_equity(self) -> float:
        """Return live equity estimate (session start + realized P&L)."""
        return max(0.0, self._session_start_equity + self._session_realized_pnl)

    def record_trade_result(self, pnl: float):
        """Record a realized P&L from a closed trade to update equity estimates."""
        self._session_realized_pnl += pnl
        if self._session_realized_pnl <= -(self._session_start_equity * config.DAILY_LOSS_LIMIT_PCT / 100.0):
            self._daily_loss_breached = True
            print(
                f"[🛑 DAILY LOSS LIMIT] Session P&L ${self._session_realized_pnl:.2f} "
                f"exceeds {config.DAILY_LOSS_LIMIT_PCT}% daily limit. ALL TRADING HALTED."
            )

    # ── Position sizing with fee adjustment ──────────────────────────────

    def _planned_amount(self, analysis: dict) -> float:
        bet_fraction = max(0.0, min(0.5, float(analysis.get("kelly_bet_fraction", 0.0) or 0.0)))
        if bet_fraction <= 0:
            return 0.0

        equity = self.current_equity()
        if equity <= 0:
            return 0.0

        kelly_amount = equity * bet_fraction
        equity_cap = equity * max(0.0, min(1.0, config.MAX_TRADE_FRACTION_OF_EQUITY))

        fee_drag = kelly_amount * config.EXCHANGE_FEE_RATE * 2  # entry + exit
        kelly_amount = max(0.0, kelly_amount - fee_drag)

        amount = min(
            config.MAX_TRADE_AMOUNT_USD,
            config.ABSOLUTE_MAX_SINGLE_TRADE_USD,
            equity_cap,
            kelly_amount,
        )
        return round(amount, 2)

    # ── Preflight checks (all safeguards aggregated) ─────────────────────

    def _preflight(self, analysis: dict, event_title: str):
        if self._daily_loss_breached:
            return False, "DAILY LOSS LIMIT breached. All trading halted for this session.", 0.0

        drawdown_pct = 0.0
        if self._session_start_equity > 0:
            drawdown_pct = (-self._session_realized_pnl / self._session_start_equity) * 100
        if drawdown_pct >= config.SESSION_DRAWDOWN_HALT_PCT:
            return False, (
                f"Session drawdown {drawdown_pct:.1f}% exceeds "
                f"{config.SESSION_DRAWDOWN_HALT_PCT}% halt threshold."
            ), 0.0

        if self._consecutive_failures >= config.MAX_CONSECUTIVE_EXECUTION_FAILURES:
            return False, "Execution circuit breaker active after repeated failures.", 0.0

        now = time.time()
        while self._trade_timestamps and (now - self._trade_timestamps[0]) > 3600:
            self._trade_timestamps.popleft()
        if len(self._trade_timestamps) >= config.MAX_TRADES_PER_HOUR:
            return False, f"Rate limit: {config.MAX_TRADES_PER_HOUR} trades/hour reached. Cooling down.", 0.0

        cooldown_remaining = config.EXECUTION_COOLDOWN_SECONDS - (now - self._last_trade_at)
        if self._last_trade_at and cooldown_remaining > 0:
            return False, f"Execution cooldown active for another {cooldown_remaining:.0f}s.", 0.0

        if analysis.get("evidence_quality") != "live":
            return False, "Execution blocked because evidence is not live.", 0.0

        confidence = float(analysis.get("confidence", 0.0) or 0.0)
        if confidence < config.MIN_CONFIDENCE_TO_TRADE:
            return False, (
                f"Confidence {confidence:.2f} is below live threshold "
                f"{config.MIN_CONFIDENCE_TO_TRADE:.2f}."
            ), 0.0

        regime = analysis.get("market_regime", "unknown")
        regime_shift = float(analysis.get("regime_shift_score", 0.0) or 0.0)
        if regime == "unstable" or regime_shift >= config.MAX_REGIME_SHIFT_SCORE:
            return False, "Execution blocked by unstable market regime.", 0.0

        api_latency_ms = analysis.get("api_latency_ms")
        if api_latency_ms and float(api_latency_ms) > config.MAX_MARKET_LATENCY_MS:
            return False, "Execution blocked by stale market latency.", 0.0

        amount = self._planned_amount(analysis)
        if amount <= 0:
            return False, "Execution blocked because Kelly sizing produced zero safe exposure.", 0.0

        plan = analysis.get("position_plan") or {}
        planned_risk = float(plan.get("risk_amount", 0.0) or 0.0)
        if planned_risk and planned_risk > config.MAX_TRADE_AMOUNT_USD:
            return False, "Execution blocked because planned position risk exceeds hard dollar cap.", 0.0

        decision = analysis.get("decision")
        token_id = analysis.get("yes_token_id") if decision == "BUY_YES" else analysis.get("no_token_id")
        if not token_id:
            return False, f"{decision} blocked for '{event_title[:40]}' because token_id is missing.", 0.0

        market_id = analysis.get("market_id", event_title[:40])
        prev_signal = self._recent_signals.get(market_id)
        if prev_signal and prev_signal != decision:
            return False, (
                f"Conflicting signal detected: previous={prev_signal}, current={decision}. "
                f"Skipping to avoid Alpha Arena-class whipsaw loss."
            ), 0.0

        return True, "", amount

    def execute_trade(self, analysis: dict, event_title: str):
        decision = analysis.get("decision")
        if decision not in ["BUY_YES", "BUY_NO"]:
            return {"status": "skipped", "reason": "No executable decision."}

        allowed, reason, amount = self._preflight(analysis, event_title)
        if not allowed:
            print(f"[SKIP] {reason}")
            return {"status": "skipped", "reason": reason, "amount": amount}

        token_id = analysis.get("yes_token_id") if decision == "BUY_YES" else analysis.get("no_token_id")

        if amount > config.ABSOLUTE_MAX_SINGLE_TRADE_USD:
            print(
                f"[🛑 LOBSTAR GUARD] Amount ${amount:.2f} exceeds absolute cap "
                f"${config.ABSOLUTE_MAX_SINGLE_TRADE_USD:.2f}. Clamped."
            )
            amount = config.ABSOLUTE_MAX_SINGLE_TRADE_USD

        if not token_id:
            print(f"[SKIP] {decision} on '{event_title[:40]}' — token_id is None. Market data incomplete.")
            return {"status": "skipped", "reason": "Missing token_id"}

        print("\n===============================")
        print("      EXECUTING TRADE          ")
        print("===============================")
        print(f"Event:  {event_title}")
        print(f"Action: {decision} | Token: {token_id}")
        print(f"Amount: ${amount} ({config.CLOB_COLLATERAL})")
        print(f"Equity: ${self.current_equity():.2f} | Session P&L: ${self._session_realized_pnl:.2f}")
        print(f"Mode:   {self.mode} | SDK: {config.CLOB_SDK}")

        if self.mode == "manual":
            print("[INFO] Bot is in MANUAL mode. Trade aborted.")
            return {"status": "manual", "amount": amount, "token_id": token_id}

        if self.mode == "shadow":
            print("[SHADOW] Order recorded for shadow evaluation only — no live post.")
            self._recent_signals[analysis.get("market_id", event_title[:40])] = decision
            self._trade_timestamps.append(time.time())
            self._last_trade_at = time.time()
            order_uid = None
            try:
                from shadow_store import LatencySample, get_shadow_store

                store = get_shadow_store()
                expected = float(analysis.get("entry_price") or 0) or None
                size = (amount / expected) if expected else None
                order_uid = store.insert_shadow_order(
                    token_id=str(token_id),
                    market_id=str(analysis.get("market_id") or event_title[:40]),
                    side="BUY",
                    price=expected,
                    size=size,
                    notional_usd=amount,
                    status="shadow_pending",
                    order_type="MARKET_FOK",
                    strategy="signal_executor",
                    reason=str(analysis.get("reason") or "")[:500],
                    meta={
                        "decision": decision,
                        "confidence": analysis.get("confidence"),
                        "event_title": event_title,
                    },
                )
                store.insert_latency_event(
                    stage="shadow_submit",
                    market_id=str(analysis.get("market_id") or ""),
                    token_id=str(token_id),
                    sample=LatencySample(
                        t_md_rx_ms=0.0,
                        t_process_ms=float(analysis.get("api_latency_ms") or 0),
                        t_decision_ms=float(analysis.get("api_latency_ms") or 0),
                        t_submit_ms=float(analysis.get("api_latency_ms") or 0) + 1.0,
                    ),
                    meta={"order_uid": order_uid},
                )
            except Exception as shadow_err:
                print(f"[SHADOW] Store write failed (non-fatal): {shadow_err}")
            return {
                "status": "shadow",
                "amount": amount,
                "token_id": token_id,
                "sdk": config.CLOB_SDK,
                "order_uid": order_uid,
            }

        if not self.client:
            print("[WARN] CLOB V2 client is offline. (Simulation Only)")
            self._recent_signals[analysis.get("market_id", event_title[:40])] = decision
            self._trade_timestamps.append(time.time())
            return {"status": "simulation", "amount": amount, "token_id": token_id}

        try:
            exec_start = time.time()
            resp = place_market_buy(
                self.client,
                token_id=token_id,
                amount_usd=float(amount),
                order_type=OrderType.FOK if OrderType else "FOK",
                tick_size=config.CLOB_DEFAULT_TICK_SIZE,
                user_usdc_balance=self.current_equity(),
            )
            exec_latency_ms = (time.time() - exec_start) * 1000

            # V2 responses may use slightly different keys; accept common shapes.
            success = False
            if isinstance(resp, dict):
                success = bool(
                    resp.get("success")
                    or resp.get("orderID")
                    or resp.get("order_id")
                    or resp.get("id")
                )
            else:
                success = resp is not None

            if success:
                self._consecutive_failures = 0
                self._last_trade_at = time.time()
                self._trade_timestamps.append(time.time())
                self._recent_signals[analysis.get("market_id", event_title[:40])] = decision

                filled_price = 0.0
                if isinstance(resp, dict):
                    filled_price = float(
                        resp.get("avg_price")
                        or resp.get("price")
                        or 0
                        or 0
                    )
                expected_price = float(analysis.get("entry_price", 0) or 0)
                if filled_price and expected_price:
                    slippage_pct = abs(filled_price - expected_price) / expected_price * 100
                    if slippage_pct > config.MAX_SLIPPAGE_PERCENT:
                        print(
                            f"[⚠️ SLIPPAGE] Filled at {filled_price:.4f} vs expected "
                            f"{expected_price:.4f} ({slippage_pct:.2f}% slippage — exceeds "
                            f"{config.MAX_SLIPPAGE_PERCENT}% cap)"
                        )

                order_id = None
                if isinstance(resp, dict):
                    order_id = resp.get("orderID") or resp.get("order_id") or resp.get("id")
                print(
                    f"[SUCCESS] V2 order confirmed! ID: {order_id} | "
                    f"Exec latency: {exec_latency_ms:.0f}ms"
                )
                print("===============================\n")
                return {
                    "status": "submitted",
                    "amount": amount,
                    "token_id": token_id,
                    "response": resp,
                    "exec_latency_ms": exec_latency_ms,
                    "sdk": config.CLOB_SDK,
                }

            self._consecutive_failures += 1
            err = resp.get("errorMsg") if isinstance(resp, dict) else str(resp)
            print(f"[REJECTED] Exchange Error: {err}")
            print("===============================\n")
            return {
                "status": "rejected",
                "amount": amount,
                "token_id": token_id,
                "response": resp,
            }

        except Exception as e:
            self._consecutive_failures += 1
            print(f"[ERROR] CLOB V2 routing failed: {e}")
            return {
                "status": "error",
                "amount": amount,
                "token_id": token_id,
                "reason": str(e),
            }

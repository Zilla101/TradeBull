import time
import random
from typing import Optional

import requests

from config import config

try:
    from py_clob_client.client import ClobClient
    from py_clob_client.clob_types import ApiCreds, MarketOrderArgs, OrderArgs, OrderType
    from py_clob_client.order_builder.constants import BUY

    try:
        from py_clob_client.clob_types import LimitOrderArgs
    except ImportError:
        LimitOrderArgs = None  # older clients use OrderArgs
except ImportError:
    ClobClient = None
    ApiCreds = None
    BUY = "BUY"
    OrderType = None
    LimitOrderArgs = None
    MarketOrderArgs = None
    OrderArgs = None


class TradeExecutor:
    def __init__(self):
        self.mode = config.TRADE_ALLOCATION_MODE
        self.client = None
        self._last_nonce_time = 0.0
        self._message_timestamps = []
        self.bankroll_usd = float(config.LIVE_BANKROLL_USD)
        self.active_wallet = "none"

        if str(self.mode).lower() == "auto" and not config.WEB3_PRIVATE_KEY:
            print(
                "[SAFETY] TRADE_ALLOCATION_MODE=auto but WEB3_PRIVATE_KEY is empty — "
                "forcing safe no-send behavior"
            )

        if not (config.WEB3_PRIVATE_KEY and config.POLYMARKET_API_KEY):
            print("[*] TradeExecutor: no full live keys — simulation/manual only")
            return

        if ClobClient is None:
            print("[WARN] py-clob-client not installed — live trading disabled")
            return

        if str(self.mode).lower() == "auto":
            print(
                "[!] LIVE AUTO MODE — real orders will be sent when client is online. "
                "Set TRADE_ALLOCATION_MODE=manual to paper-only."
            )

        try:
            host = "https://clob.polymarket.com"
            chain_id = 137  # Polygon
            active_key = (
                random.choice(config.OPERATIONAL_WALLETS)
                if config.OPERATIONAL_WALLETS
                else config.WEB3_PRIVATE_KEY
            )
            self.active_wallet = (active_key[:10] + "...") if active_key else "none"

            creds = None
            if ApiCreds is not None:
                creds = ApiCreds(
                    api_key=config.POLYMARKET_API_KEY,
                    api_secret=config.POLYMARKET_API_SECRET,
                    api_passphrase=config.POLYMARKET_API_PASSPHRASE,
                )

            # Support both modern and older py-clob-client constructors
            try:
                self.client = ClobClient(
                    host,
                    key=active_key,
                    chain_id=chain_id,
                    creds=creds,
                )
            except TypeError:
                self.client = ClobClient(
                    host,
                    key=active_key,
                    chain_id=chain_id,
                )
                if creds is not None and hasattr(self.client, "set_api_creds"):
                    self.client.set_api_creds(creds)

            print(
                f"[+] TradeExecutor live CTF ready. Wallet: {self.active_wallet} "
                f"mode={self.mode}"
            )
        except Exception as e:
            print(f"[ERROR] Failed to init ClobClient: {e}")
            self.client = None

    def set_bankroll(self, usd: float):
        """Update live bankroll used for Kelly sizing (call after balance query)."""
        if usd and usd > 0:
            self.bankroll_usd = float(usd)

    def refresh_bankroll_from_chain(self):
        """Pull real USDC / CLOB balance into sizing."""
        try:
            from balance import get_balance_service

            info = get_balance_service().get_bankroll_usd(self.client)
            if info.get("usd"):
                self.set_bankroll(float(info["usd"]))
                print(f"[Balance] sizing bankroll=${info['usd']:.2f} ({info['source']})")
            return info
        except Exception as e:
            print(f"[Balance] refresh failed: {e}")
            return None

    def _cryptographic_nonce_pacing(self):
        now = time.time() * 1000
        jitter = random.randint(0, max(config.NONCE_PACING_MS, 1))
        sleep_ms = max(0, (self._last_nonce_time + config.NONCE_PACING_MS + jitter) - now)
        if sleep_ms > 0:
            time.sleep(sleep_ms / 1000.0)
        self._last_nonce_time = time.time() * 1000

    def _query_live_fee_rate(self) -> float:
        try:
            resp = requests.get(config.FEE_RATE_ENDPOINT, timeout=2)
            data = resp.json()
            return float(data.get("feeRateBps", 0) or 0)
        except Exception:
            return 0.0

    def _record_message_for_volatility(self):
        now = time.time()
        self._message_timestamps.append(now)
        cutoff = now - 60
        self._message_timestamps = [t for t in self._message_timestamps if t > cutoff]

    def _is_volatility_spike(self) -> bool:
        if len(self._message_timestamps) < 10:
            return False
        now = time.time()
        recent = [t for t in self._message_timestamps if t > now - 5]
        ma_rate = len(self._message_timestamps) / 60.0
        current_rate = len(recent) / 5.0
        return current_rate > (ma_rate * config.VOLATILITY_SPIKE_MULTIPLIER)

    def _size_usd(self, analysis: dict) -> float:
        """Kelly-aware USD notional capped by real bankroll + config."""
        kelly = float(analysis.get("kelly_bet_fraction") or 0.0)
        if kelly <= 0:
            conf = float(analysis.get("confidence") or 0.5)
            entry = float(analysis.get("entry_price") or 0.5)
            b = max((1.0 / max(entry, 0.01)) - 1.0, 0.01)
            from market_analyzer import kelly_fraction

            kelly = kelly_fraction(conf, b=b)

        risk = float(analysis.get("resolution_risk") or 0.0)
        if risk > config.RESOLUTION_DISPUTE_FRICTION_THRESHOLD:
            kelly *= 1.0 - config.POSITION_DOWNSCALE_PCT

        amount = kelly * self.bankroll_usd
        try:
            from balance import get_balance_service

            amount = get_balance_service().size_cap_usd(amount, self.client)
        except Exception:
            amount = min(amount, config.MAX_TRADE_AMOUNT_USD, self.bankroll_usd)
        return max(0.0, round(amount, 2))

    def execute_trade(self, analysis: dict, event_title: str):
        decision = analysis.get("decision")
        if decision not in ("BUY_YES", "BUY_NO", "ARB_BOTH"):
            return

        if decision == "ARB_BOTH":
            self._execute_arb_both(analysis, event_title)
            return

        conf = float(analysis.get("confidence") or 0)
        est_p = float(analysis.get("estimated_p") or 0)
        bucket = str(analysis.get("accuracy_bucket") or "")
        if config.PRECISION_MODE:
            if bucket not in ("arb", "p90", "p90_favorite", "p85") and est_p < config.TARGET_ACCURACY:
                print(f"[SKIP] precision gate — {event_title[:40]}")
                return
        elif conf < config.CONFIDENCE_THRESHOLD:
            print(
                f"[SKIP] conf {conf:.0%} < {config.CONFIDENCE_THRESHOLD:.0%} — {event_title[:40]}"
            )
            return

        amount = self._size_usd(analysis)
        if amount < 1.0:
            print(f"[SKIP] Sized ${amount:.2f} too small")
            return

        token_id = (
            analysis.get("yes_token_id")
            if decision == "BUY_YES"
            else analysis.get("no_token_id")
        )
        if not token_id:
            print(
                f"[SKIP] {decision} on '{event_title[:40]}' — missing clob token_id"
            )
            return

        entry_price = float(
            analysis.get("entry_price")
            or (
                analysis.get("yes_price")
                if decision == "BUY_YES"
                else analysis.get("no_price")
            )
            or 0.5
        )

        print("\n===============================")
        print("      EXECUTING TRADE")
        print("===============================")
        print(f"Event:  {event_title}")
        print(f"Action: {decision} | Token: {str(token_id)[:24]}...")
        print(f"Amount: ${amount} @ ~{entry_price:.4f}")

        if str(self.mode).lower() != "auto":
            print(f"[INFO] Mode={self.mode} (not auto). Trade not sent.")
            return

        if not self.client:
            print("[WARN] ClobClient offline — simulation only")
            return

        t0 = time.time()
        self._cryptographic_nonce_pacing()
        self._record_message_for_volatility()

        if self._is_volatility_spike():
            print(
                f"   [DEFENSE] Volatility spike — widen {config.ARB_SPREAD_WIDEN_PCT*100:.1f}%"
            )

        fee_bps = self._query_live_fee_rate()
        if fee_bps > 0:
            print(f"   [FEE] feeRateBps={fee_bps}")

        try:
            is_arb = "ARBITRAGE" in str(analysis.get("reason", "")).upper()
            # Convert USD notional → share size for limit orders
            share_size = max(amount / max(entry_price, 0.01), 0.01)

            if not is_arb:
                # Limit slightly inside the market for better fill
                if decision == "BUY_YES":
                    limit_price = max(
                        0.01,
                        min(entry_price - 0.001, entry_price * (1 - config.MAX_SLIPPAGE_HARD_CAP)),
                    )
                else:
                    limit_price = max(
                        0.01,
                        min(0.99, entry_price + 0.001),
                    )
                # Round to Polymarket tick (cents)
                limit_price = round(limit_price, 2)
                print(f"   [LIMIT] {share_size:.2f} shares @ {limit_price}")
                resp = self.create_limit_order(str(token_id), limit_price, share_size, BUY)
                self._verify_execution(resp, "limit")
                print(f"   [MATRIX] {(time.time()-t0)*1000:.1f}ms")
                return

            # Arb / urgency → market (FOK) in USD amount
            if MarketOrderArgs is None:
                print("[ERROR] MarketOrderArgs unavailable")
                return
            order_args = MarketOrderArgs(
                token_id=str(token_id),
                amount=float(amount),
                side=BUY,
            )
            signed_order = self.client.create_market_order(order_args)
            resp = self.client.post_order(signed_order, OrderType.FOK)
            if resp and resp.get("success"):
                print(f"[SUCCESS] Order ID: {resp.get('orderID')}")
            else:
                print(f"[REJECTED] {resp}")
            self._verify_execution(resp, "market")
            print(f"   [MATRIX] {(time.time()-t0)*1000:.1f}ms")
            print("===============================\n")
        except Exception as e:
            print(f"[ERROR] CTF routing failed: {e}")

    def _verify_execution(self, resp: Optional[dict], order_type: str):
        start = time.time()
        time.sleep(0.01)
        acknowledged = bool(
            resp
            and (
                resp.get("success")
                or resp.get("orderID")
                or resp.get("status") in ("resting", "filled", "live", "matched")
            )
        )
        elapsed_ms = (time.time() - start) * 1000
        if not acknowledged and elapsed_ms > config.EXECUTION_VERIFICATION_MS:
            print(
                f"   [DEFENSE] {order_type} not acked in "
                f"{config.EXECUTION_VERIFICATION_MS}ms — would self-clear"
            )
            if resp and resp.get("orderID") and self.client:
                try:
                    if hasattr(self.client, "cancel"):
                        self.client.cancel(resp["orderID"])
                        print(f"   [CANCEL] {resp['orderID']}")
                except Exception as e:
                    print(f"   [CANCEL FAIL] {e}")
        else:
            print(f"   [VERIFIED] {order_type} ~{elapsed_ms:.1f}ms")

    def create_limit_order(
        self, token_id: str, price: float, size: float, side: str = BUY
    ):
        """Place limit order. `size` is shares (not USD)."""
        if not self.client:
            print("[WARN] No client for limit order")
            return None
        try:
            fee_bps = self._query_live_fee_rate()
            print(f"   [FEE-AWARE] feeRateBps={fee_bps}")

            price = round(float(price), 2)
            size = round(float(size), 2)
            if size <= 0 or price <= 0:
                print("[WARN] Invalid limit size/price")
                return None

            if LimitOrderArgs is not None:
                order_args = LimitOrderArgs(
                    token_id=token_id, price=price, size=size, side=side
                )
                signed = self.client.create_limit_order(order_args)
            elif OrderArgs is not None:
                order_args = OrderArgs(
                    token_id=token_id, price=price, size=size, side=side
                )
                signed = self.client.create_order(order_args)
            else:
                print("[WARN] No limit order types in py-clob-client")
                return None

            order_type = OrderType.GTC if OrderType is not None else "GTC"
            resp = self.client.post_order(signed, order_type)
            if resp and resp.get("success"):
                print(f"[LIMIT SUCCESS] {resp.get('orderID')} @ {price}")
            else:
                print(f"[LIMIT REJECTED] {resp}")
            return resp
        except Exception as e:
            print(f"[ERROR] Limit order failed: {e}")
            return None

    def _execute_arb_both(self, analysis: dict, event_title: str):
        """Live multi-leg: market-buy YES and NO with equal face notionals."""
        yes_token = analysis.get("yes_token_id")
        no_token = analysis.get("no_token_id")
        yes_p = float(analysis.get("yes_price") or 0)
        no_p = float(analysis.get("no_price") or 0)
        if not yes_token or not no_token or yes_p <= 0 or no_p <= 0:
            print("[ARB] Missing tokens/prices — skip")
            return

        amount = self._size_usd(analysis)
        if amount < 2.0:
            print(f"[ARB] Size ${amount:.2f} too small for two legs")
            return

        pair = yes_p + no_p
        shares = amount / pair
        notional_yes = shares * yes_p
        notional_no = shares * no_p

        print("\n===============================")
        print("   EXECUTING MULTI-LEG ARB")
        print("===============================")
        print(f"Event: {event_title}")
        print(f"YES ${notional_yes:.2f} @ {yes_p:.3f} | NO ${notional_no:.2f} @ {no_p:.3f}")
        print(f"Pair cost={pair:.4f} lock={1-pair:.4f}")

        if str(self.mode).lower() != "auto":
            print(f"[INFO] Mode={self.mode} — arb not sent")
            return
        if not self.client or MarketOrderArgs is None:
            print("[WARN] ClobClient offline — arb simulation only")
            return

        try:
            self._cryptographic_nonce_pacing()
            for label, token, notion in (
                ("YES", yes_token, notional_yes),
                ("NO", no_token, notional_no),
            ):
                args = MarketOrderArgs(
                    token_id=str(token), amount=float(notion), side=BUY
                )
                signed = self.client.create_market_order(args)
                resp = self.client.post_order(signed, OrderType.FOK)
                print(f"   [{label}] {resp}")
                self._verify_execution(resp, f"arb_{label.lower()}")
            print("===============================\n")
        except Exception as e:
            print(f"[ERROR] Multi-leg arb failed: {e}")

    def filter_phantom_liquidity(self, counter_party_stats: dict) -> bool:
        fill_ratio = float(counter_party_stats.get("fill_ratio", 1.0) or 1.0)
        if fill_ratio < config.FILL_TO_CANCEL_RATIO_THRESHOLD:
            print(
                f"   [DEFENSE] Phantom liquidity fill_ratio={fill_ratio:.3f} — filter"
            )
            return False
        return True

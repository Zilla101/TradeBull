"""
Inventory manager for TradeBull (Phase G).

- Tracks per-market YES / NO share quantities and average prices
- Enforces exposure limits (fraction of equity, max shares, max net)
- Detects complementary inventory and merges (shadow or live CTF)
- Overnight unhedged risk flags / optional flatten plans
- Feeds inventory into quote_engine skew and shadow_store.positions

Live CTF merge uses Conditional Tokens `mergePositions` when RPC + collateral
are configured. Shadow merge always works and is the default path.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from config import config

logger = logging.getLogger("tradebull.inventory")

# Minimal CTF ABI fragment for mergePositions
_CTF_MERGE_ABI = [
    {
        "name": "mergePositions",
        "type": "function",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": "collateralToken", "type": "address"},
            {"name": "parentCollectionId", "type": "bytes32"},
            {"name": "conditionId", "type": "bytes32"},
            {"name": "partition", "type": "uint256[]"},
            {"name": "amount", "type": "uint256"},
        ],
        "outputs": [],
    }
]


def _now_ms() -> int:
    return int(time.time() * 1000)


def _utc_hour() -> int:
    return datetime.now(timezone.utc).hour


@dataclass
class MarketInventory:
    market_id: str
    yes_token_id: Optional[str] = None
    no_token_id: Optional[str] = None
    condition_id: Optional[str] = None  # bytes32 hex for CTF
    yes_qty: float = 0.0
    no_qty: float = 0.0
    yes_avg: float = 0.0
    no_avg: float = 0.0
    realized_pnl: float = 0.0
    merged_shares: float = 0.0
    collateral_released_usd: float = 0.0
    mark_yes: Optional[float] = None
    mark_no: Optional[float] = None
    updated_ms: int = 0
    meta: Dict[str, Any] = field(default_factory=dict)

    @property
    def net_yes(self) -> float:
        """Positive = net long YES (more YES than NO)."""
        return self.yes_qty - self.no_qty

    @property
    def complementary(self) -> float:
        """Shares that can be merged (min of both sides)."""
        return min(max(0.0, self.yes_qty), max(0.0, self.no_qty))

    @property
    def gross_shares(self) -> float:
        return max(0.0, self.yes_qty) + max(0.0, self.no_qty)

    def notional_usd(self) -> float:
        y = self.yes_qty * (self.mark_yes if self.mark_yes is not None else self.yes_avg or 0.0)
        n = self.no_qty * (self.mark_no if self.mark_no is not None else self.no_avg or 0.0)
        return abs(y) + abs(n)

    def unrealized_pnl(self) -> float:
        u = 0.0
        if self.yes_qty and self.mark_yes is not None and self.yes_avg:
            u += self.yes_qty * (self.mark_yes - self.yes_avg)
        if self.no_qty and self.mark_no is not None and self.no_avg:
            u += self.no_qty * (self.mark_no - self.no_avg)
        return u

    def is_hedged(self, eps: float = 1e-9) -> bool:
        return abs(self.net_yes) <= eps

    def as_dict(self) -> Dict[str, Any]:
        return {
            "market_id": self.market_id,
            "yes_token_id": self.yes_token_id,
            "no_token_id": self.no_token_id,
            "condition_id": self.condition_id,
            "yes_qty": self.yes_qty,
            "no_qty": self.no_qty,
            "yes_avg": self.yes_avg,
            "no_avg": self.no_avg,
            "net_yes": self.net_yes,
            "complementary": self.complementary,
            "gross_shares": self.gross_shares,
            "notional_usd": self.notional_usd(),
            "realized_pnl": self.realized_pnl,
            "unrealized_pnl": self.unrealized_pnl(),
            "merged_shares": self.merged_shares,
            "collateral_released_usd": self.collateral_released_usd,
            "mark_yes": self.mark_yes,
            "mark_no": self.mark_no,
            "hedged": self.is_hedged(),
            "updated_ms": self.updated_ms,
        }


@dataclass
class LimitCheck:
    allowed: bool
    reason: str = ""
    max_additional_shares: float = 0.0
    max_additional_notional: float = 0.0


@dataclass
class MergeResult:
    market_id: str
    amount: float
    mode: str  # shadow | live
    success: bool
    collateral_released_usd: float = 0.0
    gas_usd: float = 0.0
    tx_hash: Optional[str] = None
    reason: str = ""
    realized_pnl_delta: float = 0.0

    def as_dict(self) -> Dict[str, Any]:
        return {
            "market_id": self.market_id,
            "amount": self.amount,
            "mode": self.mode,
            "success": self.success,
            "collateral_released_usd": self.collateral_released_usd,
            "gas_usd": self.gas_usd,
            "tx_hash": self.tx_hash,
            "reason": self.reason,
            "realized_pnl_delta": self.realized_pnl_delta,
        }


@dataclass
class FlattenPlan:
    market_id: str
    sell_yes: float = 0.0
    sell_no: float = 0.0
    reason: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "market_id": self.market_id,
            "sell_yes": self.sell_yes,
            "sell_no": self.sell_no,
            "reason": self.reason,
        }


class InventoryManager:
    """
    Session inventory ledger + risk gates + CTF merge.

    Share convention:
      BUY YES  → +yes_qty
      SELL YES → -yes_qty
      BUY NO   → +no_qty
      SELL NO  → -no_qty
    Outcome side can also be passed as outcome="YES"|"NO" with side BUY/SELL.
    """

    def __init__(
        self,
        *,
        equity_usd: Optional[float] = None,
        shadow_store: Any = None,
        mode: Optional[str] = None,
        web3_client: Any = None,  # optional web3.Web3
    ):
        self.equity_usd = float(
            equity_usd if equity_usd is not None else config.ACCOUNT_EQUITY_ESTIMATE_USD
        )
        self.store = shadow_store
        raw = (mode or config.BOT_EXECUTION_MODE or "shadow").lower()
        self.mode = "live" if raw in ("live", "auto") else "shadow"
        self.web3 = web3_client
        self._lock = threading.RLock()
        self._markets: Dict[str, MarketInventory] = {}
        self._merge_history: List[dict] = []
        # None = use clock; True/False = force for tests / ops
        self._overnight_override: Optional[bool] = None

    # ── registry ─────────────────────────────────────────────────────────

    def get(self, market_id: str) -> MarketInventory:
        with self._lock:
            if market_id not in self._markets:
                self._markets[market_id] = MarketInventory(market_id=market_id)
            return self._markets[market_id]

    def ensure_market(
        self,
        market_id: str,
        *,
        yes_token_id: Optional[str] = None,
        no_token_id: Optional[str] = None,
        condition_id: Optional[str] = None,
    ) -> MarketInventory:
        inv = self.get(market_id)
        with self._lock:
            if yes_token_id:
                inv.yes_token_id = str(yes_token_id)
            if no_token_id:
                inv.no_token_id = str(no_token_id)
            if condition_id:
                inv.condition_id = str(condition_id)
            inv.updated_ms = _now_ms()
        return inv

    def all_markets(self) -> List[MarketInventory]:
        with self._lock:
            return list(self._markets.values())

    def set_equity(self, equity_usd: float) -> None:
        self.equity_usd = max(0.0, float(equity_usd))

    def set_marks(
        self,
        market_id: str,
        *,
        mark_yes: Optional[float] = None,
        mark_no: Optional[float] = None,
    ) -> None:
        inv = self.get(market_id)
        with self._lock:
            if mark_yes is not None:
                inv.mark_yes = float(mark_yes)
            if mark_no is not None:
                inv.mark_no = float(mark_no)
            # If only one mark, infer complement ~ 1 - p for binary
            if inv.mark_yes is not None and inv.mark_no is None:
                inv.mark_no = max(0.0, min(1.0, 1.0 - inv.mark_yes))
            if inv.mark_no is not None and inv.mark_yes is None:
                inv.mark_yes = max(0.0, min(1.0, 1.0 - inv.mark_no))
            inv.updated_ms = _now_ms()
        self._persist(inv)

    # ── fills / inventory updates ────────────────────────────────────────

    def apply_fill(
        self,
        market_id: str,
        *,
        outcome: str,
        side: str,
        qty: float,
        price: float,
        token_id: Optional[str] = None,
        condition_id: Optional[str] = None,
        fee_usd: float = 0.0,
        rebate_usd: float = 0.0,
    ) -> MarketInventory:
        """
        Apply a fill to inventory.
        outcome: YES | NO
        side: BUY | SELL
        """
        outcome_u = outcome.upper()
        side_u = side.upper()
        qty = float(qty)
        price = float(price)
        if qty <= 0:
            return self.get(market_id)

        inv = self.ensure_market(
            market_id,
            yes_token_id=token_id if outcome_u == "YES" else None,
            no_token_id=token_id if outcome_u == "NO" else None,
            condition_id=condition_id,
        )

        with self._lock:
            if outcome_u == "YES":
                inv.yes_qty, inv.yes_avg, rp = self._apply_leg(
                    inv.yes_qty, inv.yes_avg, side_u, qty, price
                )
            else:
                inv.no_qty, inv.no_avg, rp = self._apply_leg(
                    inv.no_qty, inv.no_avg, side_u, qty, price
                )
            inv.realized_pnl += rp - fee_usd + rebate_usd
            inv.updated_ms = _now_ms()

        self._persist(inv)

        if config.INV_AUTO_MERGE and inv.complementary >= config.INV_MERGE_MIN_SHARES:
            self.merge_complementary(market_id)

        return inv

    @staticmethod
    def _apply_leg(
        pos: float,
        avg: float,
        side: str,
        qty: float,
        price: float,
    ) -> Tuple[float, float, float]:
        """
        Update one leg. Returns (new_pos, new_avg, realized_pnl_delta).
        Long-only share accounting: BUY increases, SELL decreases (cannot go below 0).
        """
        realized = 0.0
        if side == "BUY":
            new_pos = pos + qty
            if new_pos > 1e-12:
                new_avg = ((pos * avg) + (qty * price)) / new_pos if pos > 0 else price
            else:
                new_avg = 0.0
            return new_pos, new_avg, 0.0

        # SELL
        sell_qty = min(pos, qty)
        if sell_qty <= 0:
            return pos, avg, 0.0
        realized = sell_qty * (price - avg)
        new_pos = pos - sell_qty
        new_avg = avg if new_pos > 1e-12 else 0.0
        return new_pos, new_avg, realized

    def inventory_for_quote(self, market_id: str) -> float:
        """Net YES inventory for AS skew (YES long positive)."""
        return self.get(market_id).net_yes

    # ── limits ───────────────────────────────────────────────────────────

    def check_order(
        self,
        market_id: str,
        *,
        outcome: str,
        side: str,
        qty: float,
        price: float,
    ) -> LimitCheck:
        """
        Gate a prospective order against per-market / net / overnight rules.
        SELL reducing inventory is generally allowed.
        """
        outcome_u = outcome.upper()
        side_u = side.upper()
        qty = float(qty)
        price = float(price)
        inv = self.get(market_id)

        if qty <= 0:
            return LimitCheck(False, "zero_size")

        # Overnight unhedged: block increasing net risk
        if self._is_overnight() and config.INV_BLOCK_OVERNIGHT_UNHEDGED:
            if side_u == "BUY" and not inv.is_hedged():
                # allow buys that reduce |net| (e.g. long YES, buy NO)
                would_net = inv.net_yes + (qty if outcome_u == "YES" else -qty)
                if abs(would_net) > abs(inv.net_yes) + 1e-9:
                    return LimitCheck(
                        False,
                        "overnight_unhedged_block",
                        max_additional_shares=0.0,
                    )

        if side_u == "SELL":
            # Can only sell what we hold
            held = inv.yes_qty if outcome_u == "YES" else inv.no_qty
            if qty > held + 1e-9:
                return LimitCheck(
                    False,
                    "insufficient_inventory",
                    max_additional_shares=max(0.0, held),
                )
            return LimitCheck(True, "ok_reduce", max_additional_shares=held)

        # BUY — increasing exposure
        max_notional = self.equity_usd * config.INV_MAX_MARKET_FRACTION
        current_notional = inv.notional_usd()
        room_notional = max(0.0, max_notional - current_notional)
        order_notional = qty * price
        if order_notional > room_notional + 1e-9:
            max_sh = room_notional / price if price > 0 else 0.0
            return LimitCheck(
                False,
                "market_fraction_cap",
                max_additional_shares=max_sh,
                max_additional_notional=room_notional,
            )

        if config.INV_MAX_SHARES_PER_MARKET > 0:
            leg = inv.yes_qty if outcome_u == "YES" else inv.no_qty
            if leg + qty > config.INV_MAX_SHARES_PER_MARKET + 1e-9:
                room = max(0.0, config.INV_MAX_SHARES_PER_MARKET - leg)
                return LimitCheck(False, "max_shares_per_market", max_additional_shares=room)

        if config.INV_MAX_NET_SHARES > 0:
            delta = qty if outcome_u == "YES" else -qty
            new_net = inv.net_yes + delta
            if abs(new_net) > config.INV_MAX_NET_SHARES + 1e-9:
                # how many shares can we still add in this direction?
                if outcome_u == "YES":
                    room = max(0.0, config.INV_MAX_NET_SHARES - inv.net_yes)
                else:
                    room = max(0.0, config.INV_MAX_NET_SHARES + inv.net_yes)
                return LimitCheck(False, "max_net_shares", max_additional_shares=room)

        return LimitCheck(
            True,
            "ok",
            max_additional_shares=qty,
            max_additional_notional=room_notional,
        )

    def clip_quote_sizes(
        self,
        market_id: str,
        *,
        size_bid: float,
        size_ask: float,
        bid: float,
        ask: float,
        bid_outcome: str = "YES",
        ask_outcome: str = "YES",
    ) -> Tuple[float, float, List[str]]:
        """
        Clip AS bid/ask sizes to inventory limits.
        Default assumes quoting the YES token (bid buys YES, ask sells YES).
        """
        reasons: List[str] = []
        sb, sa = float(size_bid), float(size_ask)

        chk_bid = self.check_order(
            market_id, outcome=bid_outcome, side="BUY", qty=sb, price=bid
        )
        if not chk_bid.allowed:
            sb = min(sb, max(0.0, chk_bid.max_additional_shares))
            reasons.append(f"bid:{chk_bid.reason}")

        chk_ask = self.check_order(
            market_id, outcome=ask_outcome, side="SELL", qty=sa, price=ask
        )
        if not chk_ask.allowed:
            sa = min(sa, max(0.0, chk_ask.max_additional_shares))
            reasons.append(f"ask:{chk_ask.reason}")

        return max(0.0, sb), max(0.0, sa), reasons

    def set_overnight_override(self, value: Optional[bool]) -> None:
        """Force overnight flag (True/False) or None to follow UTC clock."""
        self._overnight_override = value

    def _is_overnight(self) -> bool:
        if self._overnight_override is not None:
            return bool(self._overnight_override)
        return _utc_hour() >= int(config.INV_OVERNIGHT_UTC_HOUR)

    # ── merge (CTF) ──────────────────────────────────────────────────────

    def merge_complementary(
        self,
        market_id: str,
        *,
        amount: Optional[float] = None,
        force_live: bool = False,
    ) -> MergeResult:
        """
        Burn min(YES, NO) pairs → release ~$1 pUSD collateral per full pair (face).

        Shadow: always local. Live: requires web3 + CTF_COLLATERAL_TOKEN + condition_id.
        """
        inv = self.get(market_id)
        with self._lock:
            max_merge = inv.complementary
            if max_merge < config.INV_MERGE_MIN_SHARES - 1e-12:
                return MergeResult(
                    market_id=market_id,
                    amount=0.0,
                    mode=self.mode,
                    success=False,
                    reason="below_min_complementary",
                )
            merge_amt = max_merge if amount is None else min(max_merge, float(amount))
            if merge_amt <= 0:
                return MergeResult(
                    market_id=market_id,
                    amount=0.0,
                    mode=self.mode,
                    success=False,
                    reason="zero_merge",
                )

            # Realized on merge: pairs redeem at $1.00 total face
            # Cost basis of pair = yes_avg + no_avg; PnL = 1.0 - cost per share pair
            cost = inv.yes_avg + inv.no_avg
            pnl_delta = merge_amt * (1.0 - cost) if cost > 0 else 0.0

            use_live = (force_live or self.mode == "live") and bool(
                config.CTF_COLLATERAL_TOKEN and inv.condition_id
            )
            tx_hash = None
            gas = 0.0
            mode = "shadow"

            if use_live:
                live = self._live_merge(inv, merge_amt)
                if not live["success"]:
                    # Fall back to shadow bookkeeping only if live failed? No — report fail
                    return MergeResult(
                        market_id=market_id,
                        amount=merge_amt,
                        mode="live",
                        success=False,
                        reason=live.get("reason", "live_merge_failed"),
                    )
                tx_hash = live.get("tx_hash")
                gas = float(live.get("gas_usd") or config.INV_MERGE_GAS_USD_ESTIMATE)
                mode = "live"
                pnl_delta -= gas

            # Apply inventory burn
            inv.yes_qty -= merge_amt
            inv.no_qty -= merge_amt
            if inv.yes_qty < 1e-12:
                inv.yes_qty = 0.0
                inv.yes_avg = 0.0
            if inv.no_qty < 1e-12:
                inv.no_qty = 0.0
                inv.no_avg = 0.0
            inv.merged_shares += merge_amt
            collateral = merge_amt * 1.0  # $1 face per pair
            inv.collateral_released_usd += collateral
            inv.realized_pnl += pnl_delta
            inv.updated_ms = _now_ms()

            result = MergeResult(
                market_id=market_id,
                amount=merge_amt,
                mode=mode,
                success=True,
                collateral_released_usd=collateral,
                gas_usd=gas,
                tx_hash=tx_hash,
                reason="merged",
                realized_pnl_delta=pnl_delta,
            )
            self._merge_history.append(result.as_dict())

        self._persist(inv)
        if self.store is not None:
            try:
                self.store.insert_pnl(
                    market_id=market_id,
                    theoretical_pnl=pnl_delta + gas,
                    realized_pnl=pnl_delta,
                    fees_usd=gas,
                    note=f"ctf_merge {mode} amt={merge_amt}",
                )
            except Exception:
                pass
        logger.info(
            "Merged %.4f pairs on %s (%s) collateral≈$%.2f pnlΔ=%.4f",
            merge_amt,
            market_id,
            mode,
            collateral,
            pnl_delta,
        )
        return result

    def merge_all_ready(self) -> List[MergeResult]:
        results = []
        for inv in self.all_markets():
            if inv.complementary >= config.INV_MERGE_MIN_SHARES:
                results.append(self.merge_complementary(inv.market_id))
        return results

    def _live_merge(self, inv: MarketInventory, amount: float) -> Dict[str, Any]:
        """Best-effort on-chain mergePositions. Returns success dict."""
        try:
            from web3 import Web3
        except ImportError:
            return {"success": False, "reason": "web3_not_installed"}

        if not config.WEB3_PROVIDER_URI or not config.WEB3_PRIVATE_KEY:
            return {"success": False, "reason": "missing_web3_credentials"}
        if not config.CTF_COLLATERAL_TOKEN:
            return {"success": False, "reason": "CTF_COLLATERAL_TOKEN_unset"}
        if not inv.condition_id:
            return {"success": False, "reason": "missing_condition_id"}

        try:
            w3 = self.web3 or Web3(Web3.HTTPProvider(config.WEB3_PROVIDER_URI))
            if not w3.is_connected():
                return {"success": False, "reason": "rpc_not_connected"}

            account = w3.eth.account.from_key(config.WEB3_PRIVATE_KEY)
            ctf = w3.eth.contract(
                address=Web3.to_checksum_address(config.CTF_ADDRESS),
                abi=_CTF_MERGE_ABI,
            )
            # Amount in collateral base units (assume 6 decimals like USDC/pUSD)
            amount_raw = int(round(amount * 1_000_000))
            if amount_raw <= 0:
                return {"success": False, "reason": "amount_raw_zero"}

            condition = inv.condition_id
            if not condition.startswith("0x"):
                condition = "0x" + condition
            parent = config.CTF_PARENT_COLLECTION_ID
            # Binary partition [1, 2] for YES/NO index sets
            partition = [1, 2]

            tx = ctf.functions.mergePositions(
                Web3.to_checksum_address(config.CTF_COLLATERAL_TOKEN),
                parent if isinstance(parent, bytes) else bytes.fromhex(parent[2:]),
                bytes.fromhex(condition[2:]),
                partition,
                amount_raw,
            ).build_transaction(
                {
                    "from": account.address,
                    "nonce": w3.eth.get_transaction_count(account.address),
                    "gas": 350_000,
                    "maxFeePerGas": w3.to_wei("50", "gwei"),
                    "maxPriorityFeePerGas": w3.to_wei("30", "gwei"),
                    "chainId": int(config.CLOB_CHAIN_ID),
                }
            )
            signed = account.sign_transaction(tx)
            tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            if receipt.status != 1:
                return {"success": False, "reason": "tx_reverted", "tx_hash": tx_hash.hex()}
            gas_used = receipt.gasUsed * (receipt.effectiveGasPrice or 0)
            gas_usd = float(w3.from_wei(gas_used, "ether")) * 0.0  # POL price unknown; use estimate
            gas_usd = config.INV_MERGE_GAS_USD_ESTIMATE
            return {
                "success": True,
                "tx_hash": tx_hash.hex(),
                "gas_usd": gas_usd,
            }
        except Exception as exc:
            logger.exception("live merge failed")
            return {"success": False, "reason": str(exc)}

    # ── overnight / flatten ──────────────────────────────────────────────

    def overnight_risk_markets(self) -> List[MarketInventory]:
        if not self._is_overnight() and not config.INV_BLOCK_OVERNIGHT_UNHEDGED:
            return []
        return [m for m in self.all_markets() if not m.is_hedged() and m.gross_shares > 0]

    def build_flatten_plans(self, *, unhedged_only: bool = True) -> List[FlattenPlan]:
        """
        Plans to sell residual net inventory (time-weighted limit chasing is
        the caller's job via execution_gateway).
        """
        plans: List[FlattenPlan] = []
        for inv in self.all_markets():
            if unhedged_only and inv.is_hedged():
                continue
            if inv.net_yes > 1e-9:
                plans.append(
                    FlattenPlan(
                        market_id=inv.market_id,
                        sell_yes=inv.net_yes,
                        reason="flatten_net_yes",
                    )
                )
            elif inv.net_yes < -1e-9:
                plans.append(
                    FlattenPlan(
                        market_id=inv.market_id,
                        sell_no=-inv.net_yes,
                        reason="flatten_net_no",
                    )
                )
        return plans

    def execute_flatten_shadow(
        self,
        plan: FlattenPlan,
        *,
        yes_price: float = 0.5,
        no_price: float = 0.5,
    ) -> MarketInventory:
        """Apply flatten as market sells in the ledger (shadow)."""
        if plan.sell_yes > 0:
            self.apply_fill(
                plan.market_id,
                outcome="YES",
                side="SELL",
                qty=plan.sell_yes,
                price=yes_price,
            )
        if plan.sell_no > 0:
            self.apply_fill(
                plan.market_id,
                outcome="NO",
                side="SELL",
                qty=plan.sell_no,
                price=no_price,
            )
        return self.get(plan.market_id)

    # ── portfolio summary ────────────────────────────────────────────────

    def summary(self) -> Dict[str, Any]:
        markets = self.all_markets()
        return {
            "equity_usd": self.equity_usd,
            "n_markets": len(markets),
            "gross_notional": sum(m.notional_usd() for m in markets),
            "realized_pnl": sum(m.realized_pnl for m in markets),
            "unrealized_pnl": sum(m.unrealized_pnl() for m in markets),
            "merged_shares": sum(m.merged_shares for m in markets),
            "collateral_released_usd": sum(m.collateral_released_usd for m in markets),
            "unhedged_markets": sum(1 for m in markets if not m.is_hedged()),
            "overnight": self._is_overnight(),
            "markets": [m.as_dict() for m in markets],
            "merge_history_tail": self._merge_history[-20:],
        }

    # ── persistence ──────────────────────────────────────────────────────

    def _persist(self, inv: MarketInventory) -> None:
        if self.store is None:
            return
        try:
            # Store YES and NO legs
            if inv.yes_token_id or inv.yes_qty:
                self.store.upsert_position(
                    market_id=inv.market_id,
                    token_id=inv.yes_token_id or f"{inv.market_id}:YES",
                    qty=inv.yes_qty,
                    side="YES",
                    avg_price=inv.yes_avg,
                    unrealized_pnl=0.0,
                    realized_pnl=inv.realized_pnl / 2.0,
                    notional_usd=inv.yes_qty * (inv.mark_yes or inv.yes_avg or 0),
                    mark_price=inv.mark_yes,
                )
            if inv.no_token_id or inv.no_qty:
                self.store.upsert_position(
                    market_id=inv.market_id,
                    token_id=inv.no_token_id or f"{inv.market_id}:NO",
                    qty=inv.no_qty,
                    side="NO",
                    avg_price=inv.no_avg,
                    unrealized_pnl=0.0,
                    realized_pnl=inv.realized_pnl / 2.0,
                    notional_usd=inv.no_qty * (inv.mark_no or inv.no_avg or 0),
                    mark_price=inv.mark_no,
                )
        except Exception as exc:
            logger.debug("persist positions failed: %s", exc)


def wire_quote_with_inventory(
    engine: Any,
    inventory: InventoryManager,
    book: Any,
    market_id: str,
    **quote_kwargs: Any,
) -> Optional[Any]:
    """
    Compute AS quote using net inventory, then clip sizes to limits.
    Returns QuoteResult or None.
    """
    inv_q = inventory.inventory_for_quote(market_id)
    quote = engine.compute_from_book(book, inventory=inv_q, **quote_kwargs)
    if quote is None:
        return None
    sb, sa, reasons = inventory.clip_quote_sizes(
        market_id,
        size_bid=quote.size_bid,
        size_ask=quote.size_ask,
        bid=quote.bid,
        ask=quote.ask,
    )
    quote.size_bid = sb
    quote.size_ask = sa
    if reasons:
        quote.meta["inventory_clip"] = reasons
    return quote

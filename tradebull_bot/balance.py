"""
Live bankroll / USDC balance helpers for TradeBull.

Priority:
  1) py-clob-client balance/allowance if available
  2) Polygon USDC.e ERC-20 balance via Web3
  3) config.LIVE_BANKROLL_USD fallback
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from config import config

# Bridged USDC on Polygon (Polymarket collateral historically USDC.e)
USDC_E_POLYGON = "0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174"
USDC_POLYGON = "0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359"  # native USDC

ERC20_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "type": "function",
    },
]


class BalanceService:
    def __init__(self):
        self._address: Optional[str] = None
        self._w3 = None
        self._init_web3()

    def _init_web3(self) -> None:
        if not config.WEB3_PRIVATE_KEY:
            return
        try:
            from eth_account import Account
            from web3 import Web3

            self._address = Account.from_key(config.WEB3_PRIVATE_KEY).address
            uri = config.WEB3_PROVIDER_URI or "https://polygon-rpc.com"
            self._w3 = Web3(Web3.HTTPProvider(uri, request_kwargs={"timeout": 12}))
            if not self._w3.is_connected():
                print(f"[Balance] RPC not connected: {uri[:40]}")
                self._w3 = None
            else:
                print(f"[Balance] Wallet {self._address[:10]}… via {uri[:40]}")
        except Exception as e:
            print(f"[Balance] web3 init failed: {e}")
            self._w3 = None

    @property
    def address(self) -> Optional[str]:
        return self._address

    def get_bankroll_usd(self, clob_client: Any = None) -> Dict[str, Any]:
        """
        Returns:
          { usd, source, address, usdc_e, usdc_native, details }
        """
        result = {
            "usd": float(config.LIVE_BANKROLL_USD),
            "source": "config.LIVE_BANKROLL_USD",
            "address": self._address,
            "usdc_e": None,
            "usdc_native": None,
            "details": {},
        }

        # 1) CLOB client helpers if present
        if clob_client is not None:
            for meth in (
                "get_balance_allowance",
                "get_collateral_balance",
                "get_balance",
            ):
                if hasattr(clob_client, meth):
                    try:
                        raw = getattr(clob_client, meth)()
                        parsed = self._parse_clob_balance(raw)
                        if parsed is not None and parsed > 0:
                            result["usd"] = parsed
                            result["source"] = f"clob.{meth}"
                            result["details"]["clob"] = raw
                            return result
                    except Exception as e:
                        result["details"][f"clob_{meth}_err"] = str(e)

        # 2) On-chain USDC
        onchain = self._onchain_usdc()
        if onchain:
            result["usdc_e"] = onchain.get("usdc_e")
            result["usdc_native"] = onchain.get("usdc_native")
            total = (onchain.get("usdc_e") or 0) + (onchain.get("usdc_native") or 0)
            if total > 0:
                result["usd"] = total
                result["source"] = "onchain_usdc"
                result["details"]["onchain"] = onchain
                return result

        return result

    def _parse_clob_balance(self, raw: Any) -> Optional[float]:
        if raw is None:
            return None
        if isinstance(raw, (int, float)):
            # often micro-units
            v = float(raw)
            return v / 1e6 if v > 1e4 else v
        if isinstance(raw, dict):
            for k in (
                "balance",
                "collateral",
                "available",
                "total",
                "usdc",
            ):
                if k in raw and raw[k] is not None:
                    try:
                        v = float(raw[k])
                        return v / 1e6 if v > 1e4 else v
                    except (TypeError, ValueError):
                        continue
        return None

    def _onchain_usdc(self) -> Optional[Dict[str, float]]:
        if not self._w3 or not self._address:
            return None
        out: Dict[str, float] = {}
        for label, addr in (
            ("usdc_e", USDC_E_POLYGON),
            ("usdc_native", USDC_POLYGON),
        ):
            try:
                c = self._w3.eth.contract(
                    address=self._w3.to_checksum_address(addr), abi=ERC20_ABI
                )
                raw = c.functions.balanceOf(
                    self._w3.to_checksum_address(self._address)
                ).call()
                try:
                    dec = int(c.functions.decimals().call())
                except Exception:
                    dec = 6
                out[label] = float(raw) / (10**dec)
            except Exception as e:
                out[f"{label}_err"] = 0.0
                out[f"{label}_err_msg"] = str(e)  # type: ignore
        return out

    def size_cap_usd(self, desired: float, clob_client: Any = None) -> float:
        """Cap desired notional by free bankroll * 0.95 and MAX_TRADE."""
        info = self.get_bankroll_usd(clob_client)
        free = float(info["usd"]) * 0.95
        cap = min(desired, free, float(config.MAX_TRADE_AMOUNT_USD))
        return max(0.0, round(cap, 2))


_bal: Optional[BalanceService] = None


def get_balance_service() -> BalanceService:
    global _bal
    if _bal is None:
        _bal = BalanceService()
    return _bal

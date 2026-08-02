"""
Polymarket CLOB V2 client factory for TradeBull.

Migrates off legacy py-clob-client (V1) onto py-clob-client-v2.
Production host remains https://clob.polymarket.com (V2 runs there post cutover).

See: https://docs.polymarket.com/v2-migration
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from config import config

try:
    from py_clob_client_v2 import (
        ApiCreds,
        ClobClient,
        MarketOrderArgs,
        OrderArgs,
        OrderType,
        PartialCreateOrderOptions,
        Side,
    )
    from py_clob_client_v2.clob_types import PostOrdersArgs

    CLOB_V2_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised when SDK missing
    ApiCreds = None  # type: ignore
    ClobClient = None  # type: ignore
    MarketOrderArgs = None  # type: ignore
    OrderArgs = None  # type: ignore
    OrderType = None  # type: ignore
    PartialCreateOrderOptions = None  # type: ignore
    Side = None  # type: ignore
    PostOrdersArgs = None  # type: ignore
    CLOB_V2_AVAILABLE = False


POLYGON_MAINNET = 137
AMOY_TESTNET = 80002


@dataclass
class ClobClientStatus:
    available: bool
    ready: bool
    host: str
    chain_id: int
    sdk: str
    reason: str = ""


def build_api_creds(
    api_key: Optional[str] = None,
    api_secret: Optional[str] = None,
    api_passphrase: Optional[str] = None,
) -> Optional[Any]:
    """Build V2 ApiCreds from explicit args or config."""
    if not CLOB_V2_AVAILABLE or ApiCreds is None:
        return None

    key = (api_key if api_key is not None else config.POLYMARKET_API_KEY) or ""
    secret = (api_secret if api_secret is not None else config.POLYMARKET_API_SECRET) or ""
    passphrase = (
        api_passphrase if api_passphrase is not None else config.POLYMARKET_API_PASSPHRASE
    ) or ""

    if not (key and secret and passphrase):
        return None

    return ApiCreds(
        api_key=key,
        api_secret=secret,
        api_passphrase=passphrase,
    )


def create_clob_client(
    *,
    host: Optional[str] = None,
    chain_id: Optional[int] = None,
    private_key: Optional[str] = None,
    creds: Optional[Any] = None,
    signature_type: Optional[int] = None,
    funder: Optional[str] = None,
    builder_code: Optional[str] = None,
    use_server_time: Optional[bool] = None,
    retry_on_error: Optional[bool] = None,
    fee_slippage: Optional[float] = None,
    require_auth: bool = True,
) -> Optional[Any]:
    """
    Construct an authenticated (or read-only) CLOB V2 client.

    When require_auth is True, needs WEB3 private key + L2 API creds.
    When False, returns a public read client (order books / prices only).
    """
    if not CLOB_V2_AVAILABLE or ClobClient is None:
        return None

    resolved_host = (host or config.CLOB_HOST).rstrip("/")
    resolved_chain = int(chain_id if chain_id is not None else config.CLOB_CHAIN_ID)
    pk = private_key if private_key is not None else config.WEB3_PRIVATE_KEY
    resolved_creds = creds if creds is not None else build_api_creds()
    sig_type = (
        signature_type
        if signature_type is not None
        else (config.CLOB_SIGNATURE_TYPE if config.CLOB_SIGNATURE_TYPE is not None else None)
    )
    funder_addr = funder if funder is not None else (config.CLOB_FUNDER_ADDRESS or None)
    builder = builder_code if builder_code is not None else (config.CLOB_BUILDER_CODE or None)

    kwargs: dict[str, Any] = {
        "host": resolved_host,
        "chain_id": resolved_chain,
        "use_server_time": (
            config.CLOB_USE_SERVER_TIME if use_server_time is None else use_server_time
        ),
        "retry_on_error": (
            config.CLOB_RETRY_ON_ERROR if retry_on_error is None else retry_on_error
        ),
        "fee_slippage": (
            config.CLOB_FEE_SLIPPAGE if fee_slippage is None else fee_slippage
        ),
    }

    if pk:
        kwargs["key"] = pk
    if resolved_creds is not None:
        kwargs["creds"] = resolved_creds
    if sig_type is not None:
        kwargs["signature_type"] = sig_type
    if funder_addr:
        kwargs["funder"] = funder_addr

    # V2 builder attribution is a single code, not HMAC headers.
    if builder:
        try:
            from py_clob_client_v2.clob_types import BuilderConfig

            kwargs["builder_config"] = BuilderConfig(builder_code=builder)
        except Exception:
            # Builder config is optional; trading still works without it.
            pass

    if require_auth and (not pk or resolved_creds is None):
        return None

    try:
        return ClobClient(**kwargs)
    except Exception as exc:
        print(f"[ERROR] Failed to create CLOB V2 client: {exc}")
        return None


def client_status(client: Optional[Any] = None) -> ClobClientStatus:
    """Report whether the V2 SDK and credentials are usable."""
    host = config.CLOB_HOST
    chain_id = config.CLOB_CHAIN_ID

    if not CLOB_V2_AVAILABLE:
        return ClobClientStatus(
            available=False,
            ready=False,
            host=host,
            chain_id=chain_id,
            sdk="missing",
            reason="py-clob-client-v2 is not installed",
        )

    if client is not None:
        return ClobClientStatus(
            available=True,
            ready=True,
            host=host,
            chain_id=chain_id,
            sdk="py-clob-client-v2",
            reason="client ready",
        )

    has_pk = bool(config.WEB3_PRIVATE_KEY)
    has_creds = bool(
        config.POLYMARKET_API_KEY
        and config.POLYMARKET_API_SECRET
        and config.POLYMARKET_API_PASSPHRASE
    )
    if not has_pk or not has_creds:
        return ClobClientStatus(
            available=True,
            ready=False,
            host=host,
            chain_id=chain_id,
            sdk="py-clob-client-v2",
            reason="missing WEB3_PRIVATE_KEY and/or Polymarket L2 API credentials",
        )

    return ClobClientStatus(
        available=True,
        ready=True,
        host=host,
        chain_id=chain_id,
        sdk="py-clob-client-v2",
        reason="credentials present (client not yet constructed)",
    )


def place_market_buy(
    client: Any,
    *,
    token_id: str,
    amount_usd: float,
    order_type: Optional[Any] = None,
    tick_size: Optional[str] = None,
    user_usdc_balance: float = 0.0,
) -> dict:
    """
    Place a V2 market buy (amount in collateral / pUSD units as USD notional).

    Uses create_and_post_market_order when available.
    """
    if client is None:
        raise RuntimeError("CLOB client is not initialized")

    ot = order_type or OrderType.FOK
    options = None
    if tick_size:
        options = PartialCreateOrderOptions(tick_size=tick_size)

    order_args = MarketOrderArgs(
        token_id=str(token_id),
        amount=float(amount_usd),
        side=Side.BUY,
        order_type=ot,
        user_usdc_balance=float(user_usdc_balance or 0.0),
    )

    if hasattr(client, "create_and_post_market_order"):
        return client.create_and_post_market_order(
            order_args=order_args,
            options=options,
            order_type=ot,
        )

    signed = client.create_market_order(order_args, options)
    return client.post_order(signed, ot)


def place_limit_order(
    client: Any,
    *,
    token_id: str,
    price: float,
    size: float,
    side: str = "BUY",
    order_type: Optional[Any] = None,
    tick_size: Optional[str] = None,
) -> dict:
    """Place a V2 resting limit order (GTC by default)."""
    if client is None:
        raise RuntimeError("CLOB client is not initialized")

    ot = order_type or OrderType.GTC
    side_enum = Side.BUY if str(side).upper() == "BUY" else Side.SELL
    options = PartialCreateOrderOptions(tick_size=tick_size) if tick_size else None

    order_args = OrderArgs(
        token_id=str(token_id),
        price=float(price),
        size=float(size),
        side=side_enum,
    )

    if hasattr(client, "create_and_post_order"):
        return client.create_and_post_order(
            order_args=order_args,
            options=options,
            order_type=ot,
        )

    signed = client.create_order(order_args, options)
    return client.post_order(signed, ot)


def get_order_book_snapshot(client: Any, token_id: str) -> Any:
    """Fetch REST order book snapshot for a token (resync path)."""
    if client is None:
        raise RuntimeError("CLOB client is not initialized")
    return client.get_order_book(str(token_id))


def post_heartbeat(client: Any, heartbeat_id: str = "") -> dict:
    """CLOB V2 trading heartbeat (dead-man related for live sessions)."""
    if client is None:
        raise RuntimeError("CLOB client is not initialized")
    return client.post_heartbeat(heartbeat_id or "")


__all__ = [
    "AMOY_TESTNET",
    "CLOB_V2_AVAILABLE",
    "ClobClientStatus",
    "POLYGON_MAINNET",
    "ApiCreds",
    "ClobClient",
    "MarketOrderArgs",
    "OrderArgs",
    "OrderType",
    "PartialCreateOrderOptions",
    "PostOrdersArgs",
    "Side",
    "build_api_creds",
    "client_status",
    "create_clob_client",
    "get_order_book_snapshot",
    "place_limit_order",
    "place_market_buy",
    "post_heartbeat",
]

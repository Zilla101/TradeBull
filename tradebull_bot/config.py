import os
import json
from dotenv import load_dotenv

load_dotenv()


def _load_openclaw_config() -> dict:
    """Load the local openclaw.json config file."""
    config_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        ".openclaw_local",
        "openclaw.json",
    )
    try:
        with open(config_path, "r") as f:
            return json.load(f)
    except Exception:
        return {}


def _resolve_openclaw_token() -> str:
    """Resolve the OpenClaw gateway token.

    Priority:
        1. OPENCLAW_GATEWAY_TOKEN env var (if non-empty)
        2. Token embedded in the local openclaw.json config file
        3. Empty string (gateway will run in auth-none mode)
    """
    env_token = os.getenv("OPENCLAW_GATEWAY_TOKEN", "").strip()
    if env_token:
        return env_token

    data = _load_openclaw_config()
    token = data.get("gateway", {}).get("auth", {}).get("token", "")
    if token:
        return token

    return ""


def _resolve_openclaw_auth_mode() -> str:
    """Resolve the gateway's auth mode ('none', 'token', etc.).

    When mode is 'none' the gateway rejects Bearer headers, so we must
    skip sending the Authorization header entirely.
    """
    data = _load_openclaw_config()
    return data.get("gateway", {}).get("auth", {}).get("mode", "token")


class Config:
    # Polymarket API (L2 HMAC — same headers in CLOB V2)
    POLYMARKET_API_KEY = os.getenv("POLYMARKET_API_KEY", "")
    POLYMARKET_API_SECRET = os.getenv("POLYMARKET_API_SECRET", "")
    POLYMARKET_API_PASSPHRASE = os.getenv("POLYMARKET_API_PASSPHRASE", "")

    # CLOB V2 (production host unchanged after 2026-04-28 cutover)
    # Docs: https://docs.polymarket.com/v2-migration
    CLOB_HOST = os.getenv("CLOB_HOST", "https://clob.polymarket.com").rstrip("/")
    CLOB_CHAIN_ID = int(os.getenv("CLOB_CHAIN_ID", "137"))  # 137 Polygon, 80002 Amoy
    CLOB_WS_URL = os.getenv("CLOB_WS_URL", "wss://ws-subscriptions-clob.polymarket.com/ws/market")
    CLOB_SDK = "py-clob-client-v2"
    # Collateral on V2 is pUSD (not USDC.e). Tracking label only unless wrapping is automated.
    CLOB_COLLATERAL = os.getenv("CLOB_COLLATERAL", "pUSD")
    # Optional builder attribution (bytes32 hex). Empty = none.
    CLOB_BUILDER_CODE = os.getenv("CLOB_BUILDER_CODE", "").strip()
    # Signature type: 0=EOA, 1=POLY_PROXY, 2=POLY_GNOSIS_SAFE (None = SDK default)
    _sig = os.getenv("CLOB_SIGNATURE_TYPE", "").strip()
    CLOB_SIGNATURE_TYPE = int(_sig) if _sig != "" else None
    CLOB_FUNDER_ADDRESS = os.getenv("CLOB_FUNDER_ADDRESS", "").strip()
    CLOB_USE_SERVER_TIME = os.getenv("CLOB_USE_SERVER_TIME", "false").lower() in (
        "1",
        "true",
        "yes",
    )
    CLOB_RETRY_ON_ERROR = os.getenv("CLOB_RETRY_ON_ERROR", "false").lower() in (
        "1",
        "true",
        "yes",
    )
    CLOB_FEE_SLIPPAGE = float(os.getenv("CLOB_FEE_SLIPPAGE", "0"))
    # Default tick size when posting without market metadata
    CLOB_DEFAULT_TICK_SIZE = os.getenv("CLOB_DEFAULT_TICK_SIZE", "0.01")

    # Bot operating mode: shadow (default) | live | manual
    # shadow = SQLite sim only; live = real CLOB posts; manual = human gate
    BOT_EXECUTION_MODE = os.getenv("BOT_EXECUTION_MODE", "shadow").strip().lower()

    # Shadow / research SQLite path
    SHADOW_DB_PATH = os.getenv(
        "SHADOW_DB_PATH",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "shadow_trading.db"),
    )

    # ── Phase E: Avellaneda–Stoikov quote engine (log-odds space) ────────
    # r = mid_x - q*γ*σ²*τ - (1/γ)*ln(1+γ/k); half-spread from AS optimal δ
    AS_GAMMA = float(os.getenv("AS_GAMMA", "0.1"))          # risk aversion
    AS_KAPPA = float(os.getenv("AS_KAPPA", "1.5"))          # order-arrival intensity k
    AS_SIGMA = float(os.getenv("AS_SIGMA", "0.35"))         # log-odds vol (per sqrt-horizon unit)
    AS_HORIZON_HOURS = float(os.getenv("AS_HORIZON_HOURS", "6.0"))
    AS_QUOTE_SIZE = float(os.getenv("AS_QUOTE_SIZE", "25.0"))  # shares per side
    AS_MAX_INVENTORY = float(os.getenv("AS_MAX_INVENTORY", "200.0"))
    AS_MIN_HALF_SPREAD = float(os.getenv("AS_MIN_HALF_SPREAD", "0.01"))  # in price space
    AS_MAX_HALF_SPREAD = float(os.getenv("AS_MAX_HALF_SPREAD", "0.12"))
    AS_TICK_SIZE = float(os.getenv("AS_TICK_SIZE", "0.01"))
    AS_EXTREME_LOW = float(os.getenv("AS_EXTREME_LOW", "0.10"))
    AS_EXTREME_HIGH = float(os.getenv("AS_EXTREME_HIGH", "0.90"))
    AS_EXTREME_WIDEN = float(os.getenv("AS_EXTREME_WIDEN", "1.75"))  # multiplier near extremes
    AS_TOXIC_IMBALANCE = float(os.getenv("AS_TOXIC_IMBALANCE", "0.45"))
    AS_TOXIC_WIDEN = float(os.getenv("AS_TOXIC_WIDEN", "1.5"))
    AS_TTR_FULL_WIDEN_HOURS = float(os.getenv("AS_TTR_FULL_WIDEN_HOURS", "2.0"))
    AS_TTR_WIDEN = float(os.getenv("AS_TTR_WIDEN", "1.6"))
    AS_INVENTORY_SKEW_STRENGTH = float(os.getenv("AS_INVENTORY_SKEW_STRENGTH", "1.0"))

    # ── Phase E: fill simulator (shadow execution model) ─────────────────
    FILL_LATENCY_MS_MEAN = float(os.getenv("FILL_LATENCY_MS_MEAN", "45"))
    FILL_LATENCY_MS_STD = float(os.getenv("FILL_LATENCY_MS_STD", "25"))
    FILL_LATENCY_MS_MAX = float(os.getenv("FILL_LATENCY_MS_MAX", "250"))
    # Fraction of size at our price assumed ahead in queue (0=front, 1=back)
    FILL_QUEUE_AHEAD_FRAC = float(os.getenv("FILL_QUEUE_AHEAD_FRAC", "0.5"))
    # Maker fill: use opposite-side volume * this as "aggressor flow" proxy per check
    FILL_MAKER_FLOW_FRAC = float(os.getenv("FILL_MAKER_FLOW_FRAC", "0.15"))
    # Estimated adverse mid move after maker fill (bps of price), before book mark
    FILL_DEFAULT_ADVERSE_BPS = float(os.getenv("FILL_DEFAULT_ADVERSE_BPS", "8.0"))
    FILL_MAKER_REBATE_BPS = float(os.getenv("FILL_MAKER_REBATE_BPS", "2.0"))  # shadow estimate
    FILL_TAKER_FEE_BPS = float(os.getenv("FILL_TAKER_FEE_BPS", "20.0"))

    # ── Phase F: execution gateway + dead-man switch ─────────────────────
    # Polymarket batch order endpoint: max 15 actions per request (research)
    EXEC_MAX_BATCH_SIZE = int(os.getenv("EXEC_MAX_BATCH_SIZE", "15"))
    EXEC_POST_ONLY_DEFAULT = os.getenv("EXEC_POST_ONLY_DEFAULT", "true").lower() in (
        "1",
        "true",
        "yes",
    )
    EXEC_DEFAULT_ORDER_TYPE = os.getenv("EXEC_DEFAULT_ORDER_TYPE", "GTC")
    # Live posts require BOT_EXECUTION_MODE=live AND this not false
    EXEC_LIVE_ENABLED = os.getenv("EXEC_LIVE_ENABLED", "true").lower() in (
        "1",
        "true",
        "yes",
    )

    DEAD_MAN_ENABLED = os.getenv("DEAD_MAN_ENABLED", "true").lower() in (
        "1",
        "true",
        "yes",
    )
    DEAD_MAN_AUTO_CANCEL = os.getenv("DEAD_MAN_AUTO_CANCEL", "true").lower() in (
        "1",
        "true",
        "yes",
    )
    # After a trip, refuse new places until reset or cooldown expires (0 = manual reset only)
    DEAD_MAN_COOLDOWN_S = float(os.getenv("DEAD_MAN_COOLDOWN_S", "60"))
    DEAD_MAN_HEARTBEAT_TIMEOUT_S = float(os.getenv("DEAD_MAN_HEARTBEAT_TIMEOUT_S", "15"))

    # ── Phase G: inventory / CTF merge / exposure limits ─────────────────
    # Max notional per market as fraction of equity (research: e.g. 5%)
    INV_MAX_MARKET_FRACTION = float(
        os.getenv("INV_MAX_MARKET_FRACTION", os.getenv("MAX_TRADE_FRACTION_OF_EQUITY", "0.05"))
    )
    # Max absolute shares (YES or NO) per market; 0 = disabled
    INV_MAX_SHARES_PER_MARKET = float(os.getenv("INV_MAX_SHARES_PER_MARKET", "500"))
    # Max net |YES - NO| shares before hard block on loading side
    INV_MAX_NET_SHARES = float(os.getenv("INV_MAX_NET_SHARES", "300"))
    # Auto-merge when min(yes,no) >= this share count
    INV_MERGE_MIN_SHARES = float(os.getenv("INV_MERGE_MIN_SHARES", "1.0"))
    INV_AUTO_MERGE = os.getenv("INV_AUTO_MERGE", "true").lower() in ("1", "true", "yes")
    # Overnight: if True, unhedged net inventory triggers flatten recommendation / block
    INV_BLOCK_OVERNIGHT_UNHEDGED = os.getenv("INV_BLOCK_OVERNIGHT_UNHEDGED", "true").lower() in (
        "1",
        "true",
        "yes",
    )
    # UTC hour after which "overnight" risk applies (default 22:00 UTC)
    INV_OVERNIGHT_UTC_HOUR = int(os.getenv("INV_OVERNIGHT_UTC_HOUR", "22"))
    # Estimated gas cost (USD) reserved when planning live merges
    INV_MERGE_GAS_USD_ESTIMATE = float(os.getenv("INV_MERGE_GAS_USD_ESTIMATE", "0.05"))
    # CTF / collateral addresses (Polygon). Override if Polymarket publishes V2 moves.
    # Classic Conditional Tokens Framework on Polygon:
    CTF_ADDRESS = os.getenv(
        "CTF_ADDRESS", "0x4D97DCd97eC945f40cF65F87097ACe5EA0476045"
    )
    # pUSD collateral (V2). Empty = skip live merge (shadow-only merge still works).
    CTF_COLLATERAL_TOKEN = os.getenv("CTF_COLLATERAL_TOKEN", "").strip()
    # parentCollectionId for top-level markets is bytes32(0)
    CTF_PARENT_COLLECTION_ID = os.getenv(
        "CTF_PARENT_COLLECTION_ID",
        "0x" + "00" * 32,
    )

    # ── Phase I: live canary (strict caps; default OFF / dry-run) ────────
    # Master arm: must be true AND CLI --live AND credentials for real posts
    CANARY_ENABLED = os.getenv("CANARY_ENABLED", "false").lower() in ("1", "true", "yes")
    # Extra arm bit to reduce accidental live posts (must be "ARMED")
    CANARY_ARM = os.getenv("CANARY_ARM", "").strip()
    CANARY_REQUIRE_SHADOW_GATES = os.getenv("CANARY_REQUIRE_SHADOW_GATES", "true").lower() in (
        "1",
        "true",
        "yes",
    )
    # Comma-separated token_ids (YES outcome tokens). Empty = dry-run cannot live.
    CANARY_TOKEN_IDS = [
        t.strip() for t in os.getenv("CANARY_TOKEN_IDS", "").split(",") if t.strip()
    ]
    CANARY_MARKET_ID = os.getenv("CANARY_MARKET_ID", "canary").strip() or "canary"
    # Hard capital caps (USD notional)
    CANARY_MAX_SESSION_NOTIONAL_USD = float(os.getenv("CANARY_MAX_SESSION_NOTIONAL_USD", "25.0"))
    CANARY_MAX_ORDER_NOTIONAL_USD = float(os.getenv("CANARY_MAX_ORDER_NOTIONAL_USD", "5.0"))
    CANARY_MAX_QUOTE_SIZE = float(os.getenv("CANARY_MAX_QUOTE_SIZE", "10.0"))  # shares
    CANARY_MAX_OPEN_ORDERS = int(os.getenv("CANARY_MAX_OPEN_ORDERS", "4"))
    CANARY_MAX_CYCLES = int(os.getenv("CANARY_MAX_CYCLES", "20"))
    CANARY_CYCLE_SECONDS = float(os.getenv("CANARY_CYCLE_SECONDS", "30"))
    CANARY_MAX_SESSION_MINUTES = float(os.getenv("CANARY_MAX_SESSION_MINUTES", "30"))
    CANARY_SESSION_LOSS_HALT_USD = float(os.getenv("CANARY_SESSION_LOSS_HALT_USD", "5.0"))
    CANARY_POST_ONLY = os.getenv("CANARY_POST_ONLY", "true").lower() in ("1", "true", "yes")

    # Shadow gate thresholds (must clear before live arm)
    GATE_MIN_SHADOW_ORDERS = int(os.getenv("GATE_MIN_SHADOW_ORDERS", "30"))
    GATE_MIN_SHADOW_FILLS = int(os.getenv("GATE_MIN_SHADOW_FILLS", "10"))
    GATE_MIN_NET_PNL = float(os.getenv("GATE_MIN_NET_PNL", "0.0"))
    GATE_MAX_DRAWDOWN = float(os.getenv("GATE_MAX_DRAWDOWN", "0.15"))  # 15%
    GATE_MIN_FILL_RATE = float(os.getenv("GATE_MIN_FILL_RATE", "0.05"))
    GATE_MAX_FILL_RATE = float(os.getenv("GATE_MAX_FILL_RATE", "0.95"))
    GATE_MAX_ADVERSE_BPS = float(os.getenv("GATE_MAX_ADVERSE_BPS", "50.0"))
    GATE_MAX_LATENCY_P99_MS = float(os.getenv("GATE_MAX_LATENCY_P99_MS", "1500"))
    GATE_MIN_WIN_RATE = float(os.getenv("GATE_MIN_WIN_RATE", "0.45"))
    # Allow gate fail for unit tests / dry ops only when explicitly set
    GATE_ALLOW_FAIL_OVERRIDE = os.getenv("GATE_ALLOW_FAIL_OVERRIDE", "false").lower() in (
        "1",
        "true",
        "yes",
    )

    # ── Phase J: production shadow MM daemon (always shadow / no live) ───
    # Comma-separated YES token ids to quote. Empty → synthetic demo book only.
    SHADOW_MM_TOKEN_IDS = [
        t.strip() for t in os.getenv("SHADOW_MM_TOKEN_IDS", "").split(",") if t.strip()
    ]
    # Optional parallel market ids (same length as tokens); else shadow-mm-{i}
    SHADOW_MM_MARKET_IDS = [
        t.strip() for t in os.getenv("SHADOW_MM_MARKET_IDS", "").split(",") if t.strip()
    ]
    SHADOW_MM_QUOTE_INTERVAL_S = float(os.getenv("SHADOW_MM_QUOTE_INTERVAL_S", "15"))
    SHADOW_MM_USE_WS = os.getenv("SHADOW_MM_USE_WS", "true").lower() in ("1", "true", "yes")
    SHADOW_MM_REST_FALLBACK = os.getenv("SHADOW_MM_REST_FALLBACK", "true").lower() in (
        "1",
        "true",
        "yes",
    )
    SHADOW_MM_SIM_FILLS = os.getenv("SHADOW_MM_SIM_FILLS", "true").lower() in (
        "1",
        "true",
        "yes",
    )
    SHADOW_MM_MAX_MARKETS = int(os.getenv("SHADOW_MM_MAX_MARKETS", "10"))
    SHADOW_MM_MAX_QUOTE_SIZE = float(os.getenv("SHADOW_MM_MAX_QUOTE_SIZE", "25.0"))
    SHADOW_MM_MAX_ORDER_NOTIONAL_USD = float(
        os.getenv("SHADOW_MM_MAX_ORDER_NOTIONAL_USD", "50.0")
    )
    SHADOW_MM_MAX_OPEN_ORDERS_PER_TOKEN = int(
        os.getenv("SHADOW_MM_MAX_OPEN_ORDERS_PER_TOKEN", "4")
    )
    SHADOW_MM_ROLLUP_EVERY_N = int(os.getenv("SHADOW_MM_ROLLUP_EVERY_N", "20"))
    SHADOW_MM_STATUS_EVERY_S = float(os.getenv("SHADOW_MM_STATUS_EVERY_S", "60"))
    SHADOW_MM_STALE_BOOK_MS = int(os.getenv("SHADOW_MM_STALE_BOOK_MS", "8000"))
    SHADOW_MM_HEALTH_PATH = os.getenv(
        "SHADOW_MM_HEALTH_PATH",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "shadow_mm_health.json"),
    )
    # 0 = run forever; >0 stops after N quote cycles (all markets count as one cycle)
    SHADOW_MM_MAX_CYCLES = int(os.getenv("SHADOW_MM_MAX_CYCLES", "0"))
    SHADOW_MM_ALLOW_SYNTHETIC = os.getenv("SHADOW_MM_ALLOW_SYNTHETIC", "true").lower() in (
        "1",
        "true",
        "yes",
    )

    # ── Phase K: fill calibration + gate tuning ──────────────────────────
    FILL_CALIBRATION_PATH = os.getenv(
        "FILL_CALIBRATION_PATH",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "fill_calibration.json"),
    )
    GATE_TUNING_PATH = os.getenv(
        "GATE_TUNING_PATH",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "gate_tuning.json"),
    )
    # Auto-load calibration into FillSimulator when path exists
    FILL_USE_CALIBRATION = os.getenv("FILL_USE_CALIBRATION", "true").lower() in (
        "1",
        "true",
        "yes",
    )
    # Gate tuner: safety buffers (multipliers / pads)
    GATE_TUNE_DD_BUFFER = float(os.getenv("GATE_TUNE_DD_BUFFER", "1.25"))
    GATE_TUNE_LAT_BUFFER = float(os.getenv("GATE_TUNE_LAT_BUFFER", "1.20"))
    GATE_TUNE_ADVERSE_BUFFER = float(os.getenv("GATE_TUNE_ADVERSE_BUFFER", "1.15"))
    GATE_TUNE_FILL_BAND = float(os.getenv("GATE_TUNE_FILL_BAND", "0.15"))  # ± around empirical
    GATE_TUNE_MIN_SAMPLES = int(os.getenv("GATE_TUNE_MIN_SAMPLES", "20"))

    # Web3 / RPC
    WEB3_PROVIDER_URI = os.getenv("WEB3_PROVIDER_URI", "")
    WEB3_PRIVATE_KEY = os.getenv("WEB3_PRIVATE_KEY", "")

    # Telegram Alerts
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

    # AI Engine
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENCLAW_API_BASE = os.getenv("OPENCLAW_API_BASE", "http://127.0.0.1:18789/v1")
    OPENCLAW_GATEWAY_TOKEN = _resolve_openclaw_token()

    # Trading Risk Parameters
    TRADE_ALLOCATION_MODE = os.getenv("TRADE_ALLOCATION_MODE", "manual")
    MAX_TRADE_AMOUNT_USD = float(os.getenv("MAX_TRADE_AMOUNT_USD", "100.00"))
    MAX_SLIPPAGE_PERCENT = float(os.getenv("MAX_SLIPPAGE_PERCENT", "1.5"))
    ACCOUNT_EQUITY_ESTIMATE_USD = float(os.getenv("ACCOUNT_EQUITY_ESTIMATE_USD", "1000.00"))
    MIN_CONFIDENCE_TO_TRADE = float(os.getenv("MIN_CONFIDENCE_TO_TRADE", "0.72"))
    MAX_TRADE_FRACTION_OF_EQUITY = float(os.getenv("MAX_TRADE_FRACTION_OF_EQUITY", "0.05"))
    MAX_MARKET_LATENCY_MS = int(os.getenv("MAX_MARKET_LATENCY_MS", "1500"))
    MAX_ALLOWED_MACRO_RISK = float(os.getenv("MAX_ALLOWED_MACRO_RISK", "0.65"))
    MAX_REGIME_SHIFT_SCORE = float(os.getenv("MAX_REGIME_SHIFT_SCORE", "0.55"))
    EXECUTION_COOLDOWN_SECONDS = int(os.getenv("EXECUTION_COOLDOWN_SECONDS", "20"))
    MAX_CONSECUTIVE_EXECUTION_FAILURES = int(os.getenv("MAX_CONSECUTIVE_EXECUTION_FAILURES", "3"))

    # ── NEW: Lobstar/Alpha-Arena safeguards ─────────────────────────────
    # Daily loss limit (% of initial equity). Halt all trading if breached.
    DAILY_LOSS_LIMIT_PCT = float(os.getenv("DAILY_LOSS_LIMIT_PCT", "10.0"))

    # Session drawdown breaker (% of session-start equity). Pause trading.
    SESSION_DRAWDOWN_HALT_PCT = float(os.getenv("SESSION_DRAWDOWN_HALT_PCT", "15.0"))

    # Max trades per hour (rate limiter to prevent cost erosion)
    MAX_TRADES_PER_HOUR = int(os.getenv("MAX_TRADES_PER_HOUR", "12"))

    # Per-transaction absolute hard cap (Lobstar safeguard: overrides Kelly)
    ABSOLUTE_MAX_SINGLE_TRADE_USD = float(os.getenv("ABSOLUTE_MAX_SINGLE_TRADE_USD", "200.00"))

    # Estimated exchange fee per trade (as decimal, e.g. 0.002 = 0.2%)
    # Used to adjust Kelly sizing for fee drag
    EXCHANGE_FEE_RATE = float(os.getenv("EXCHANGE_FEE_RATE", "0.002"))

    # OpenClaw gateway auth mode (resolved from openclaw.json)
    # "none" = don't send Authorization header; "token" = send Bearer token
    OPENCLAW_AUTH_MODE = _resolve_openclaw_auth_mode()

    # Maximum OpenClaw retry backoff (seconds) to avoid stalling scan loop
    OPENCLAW_MAX_RETRY_BACKOFF = int(os.getenv("OPENCLAW_MAX_RETRY_BACKOFF", "4"))
    OPENCLAW_MAX_RETRIES = int(os.getenv("OPENCLAW_MAX_RETRIES", "3"))


config = Config()

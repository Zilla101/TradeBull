import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Polymarket API
    POLYMARKET_API_KEY = os.getenv("POLYMARKET_API_KEY", "")
    POLYMARKET_API_SECRET = os.getenv("POLYMARKET_API_SECRET", "")
    POLYMARKET_API_PASSPHRASE = os.getenv("POLYMARKET_API_PASSPHRASE", "")

    # Web3 / RPC
    WEB3_PROVIDER_URI = os.getenv("WEB3_PROVIDER_URI", "")
    WEB3_PRIVATE_KEY = os.getenv("WEB3_PRIVATE_KEY", "")

    # Telegram Alerts
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

    # AI Engine — Google GenAI (Gemini). Optional enrichment only.
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "") or os.getenv("GOOGLE_API_KEY", "")
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "") or GEMINI_API_KEY
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    GEMINI_MIN_INTERVAL_S = float(os.getenv("GEMINI_MIN_INTERVAL_S", "13"))
    # AI layer: quant_brain always runs (handles AI job without OpenClaw)
    # brain  = local Quant Brain only (default)
    # hybrid = brain + Gemini second opinion when key/quota allow
    # off    = math only, brain narrative without veto
    AI_MODE = os.getenv("AI_MODE", "brain").strip().lower()
    # legacy flag: if true, forces hybrid
    AI_ENRICHMENT = os.getenv("AI_ENRICHMENT", "false").lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    if AI_ENRICHMENT and AI_MODE == "brain":
        AI_MODE = "hybrid"

    # ── Pure quant / precision gate (90% conditional accuracy path) ──────────
    # PRECISION_MODE: only trade arb OR p_true ≥ TARGET_ACCURACY (default 0.90)
    PRECISION_MODE = os.getenv("PRECISION_MODE", "true").lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    TARGET_ACCURACY = float(os.getenv("TARGET_ACCURACY", "0.90"))
    MIN_EDGE = float(os.getenv("MIN_EDGE", "0.03"))  # p_true − market
    MIN_EV = float(os.getenv("MIN_EV", "0.02"))
    KELLY_FRACTION = float(os.getenv("KELLY_FRACTION", "0.25"))  # quarter-Kelly
    PROB_SHRINKAGE = float(os.getenv("PROB_SHRINKAGE", "0.65"))  # toward market
    MAX_P_DEVIATION = float(os.getenv("MAX_P_DEVIATION", "0.12"))
    MIN_VOLUME_24H = float(os.getenv("MIN_VOLUME_24H", "5000"))
    FEE_BUFFER = float(os.getenv("FEE_BUFFER", "0.01"))  # arb if YES+NO < 1−buffer
    # Favorite ride band: [TARGET_ACCURACY, FAVORITE_MAX_PRICE]
    FAVORITE_MAX_PRICE = float(os.getenv("FAVORITE_MAX_PRICE", "0.97"))
    MULTI_LEG_ARB = os.getenv("MULTI_LEG_ARB", "true").lower() in (
        "1",
        "true",
        "yes",
        "on",
    )

    # External odds (The Odds API — https://the-odds-api.com)
    THE_ODDS_API_KEY = os.getenv("THE_ODDS_API_KEY", "")
    ODDS_CACHE_SECONDS = float(os.getenv("ODDS_CACHE_SECONDS", "120"))

    # Trading Risk Parameters
    TRADE_ALLOCATION_MODE = os.getenv("TRADE_ALLOCATION_MODE", "manual")
    MAX_TRADE_AMOUNT_USD = float(os.getenv("MAX_TRADE_AMOUNT_USD", "100.00"))
    MAX_SLIPPAGE_PERCENT = float(os.getenv("MAX_SLIPPAGE_PERCENT", "1.5"))
    LIVE_BANKROLL_USD = float(os.getenv("LIVE_BANKROLL_USD", "1000.00"))

    # Configurable thresholds (ALGO_STRATEGY.md)
    CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.70"))
    ARB_SPREAD_THRESHOLD = float(os.getenv("ARB_SPREAD_THRESHOLD", "0.99"))
    STOP_LOSS_PCT = float(os.getenv("STOP_LOSS_PCT", "5.0"))
    TRAILING_STOP_PCT = float(os.getenv("TRAILING_STOP_PCT", "3.0"))
    SCAN_INTERVAL_SECONDS = int(os.getenv("SCAN_INTERVAL_SECONDS", "30"))

    # 35¢ hunt band (quality over quantity — avoid dust lottery tickets)
    HUNT_PRICE_MAX = float(os.getenv("HUNT_PRICE_MAX", "0.35"))
    HUNT_PRICE_MIN = float(os.getenv("HUNT_PRICE_MIN", "0.05"))
    MIN_KELLY_FRACTION = float(os.getenv("MIN_KELLY_FRACTION", "0.005"))

    # Risk guards
    MAX_OPEN_POSITIONS = int(os.getenv("MAX_OPEN_POSITIONS", "8"))
    MAX_DAILY_LOSS_PCT = float(os.getenv("MAX_DAILY_LOSS_PCT", "10.0"))
    DEMO_INITIAL_BALANCE = float(os.getenv("DEMO_INITIAL_BALANCE", "1000.0"))
    TAKE_PROFIT_PCT = float(os.getenv("TAKE_PROFIT_PCT", "20.0"))

    # Order book / microstructure filters
    MAX_BOOK_SPREAD = float(os.getenv("MAX_BOOK_SPREAD", "0.04"))  # 4¢
    MIN_BOOK_DEPTH_USD = float(os.getenv("MIN_BOOK_DEPTH_USD", "50"))
    BOOK_DEPTH_BAND = float(os.getenv("BOOK_DEPTH_BAND", "0.02"))  # 2¢ from top
    MIN_HOURS_TO_RESOLVE = float(os.getenv("MIN_HOURS_TO_RESOLVE", "2.0"))
    REQUIRE_BOOK_FILTER = os.getenv("REQUIRE_BOOK_FILTER", "true").lower() in (
        "1",
        "true",
        "yes",
        "on",
    )

    # Persistence
    SQLITE_PATH = os.getenv("SQLITE_PATH", "tradebull.db")

    # Universe scan — page all (or cap) Polymarket markets, deep-analyze top N
    SCAN_UNIVERSE_CAP = int(os.getenv("SCAN_UNIVERSE_CAP", "2000"))  # max markets to page
    SCAN_DEEP_LIMIT = int(os.getenv("SCAN_DEEP_LIMIT", "40"))  # full quant+book per cycle
    SCAN_MIN_VOLUME = float(os.getenv("SCAN_MIN_VOLUME", "1000"))  # fast filter
    SCAN_CACHE_SECONDS = float(os.getenv("SCAN_CACHE_SECONDS", "45"))
    SCAN_PAGE_DELAY_S = float(os.getenv("SCAN_PAGE_DELAY_S", "0.05"))

    # High-Performance Security & Domination Blueprints
    NONCE_PACING_MS = int(os.getenv("NONCE_PACING_MS", "50"))
    EXECUTION_VERIFICATION_MS = int(os.getenv("EXECUTION_VERIFICATION_MS", "150"))
    FILL_TO_CANCEL_RATIO_THRESHOLD = float(os.getenv("FILL_TO_CANCEL_RATIO_THRESHOLD", "0.02"))
    ARB_SPREAD_WIDEN_PCT = float(os.getenv("ARB_SPREAD_WIDEN_PCT", "0.03"))
    VOLATILITY_SPIKE_MULTIPLIER = float(os.getenv("VOLATILITY_SPIKE_MULTIPLIER", "2.0"))
    FEE_RATE_ENDPOINT = os.getenv("FEE_RATE_ENDPOINT", "https://clob.polymarket.com/fee-rate")
    MAX_SLIPPAGE_HARD_CAP = float(os.getenv("MAX_SLIPPAGE_HARD_CAP", "0.01"))

    # RPC / Resilience
    RPC_ENDPOINTS = [
        e.strip()
        for e in os.getenv(
            "RPC_ENDPOINTS",
            "https://polygon-rpc.com,https://polygon-bor-rpc.publicnode.com",
        ).split(",")
        if e.strip()
    ]

    # Hedging / Resilience
    RESOLUTION_DISPUTE_FRICTION_THRESHOLD = float(
        os.getenv("RESOLUTION_DISPUTE_FRICTION_THRESHOLD", "0.6")
    )
    POSITION_DOWNSCALE_PCT = float(os.getenv("POSITION_DOWNSCALE_PCT", "0.75"))

    # Wallet rotation for nonce obfuscation
    OPERATIONAL_WALLETS = [WEB3_PRIVATE_KEY] if WEB3_PRIVATE_KEY else []
    if os.getenv("OPERATIONAL_WALLETS"):
        OPERATIONAL_WALLETS = [
            w.strip() for w in os.getenv("OPERATIONAL_WALLETS").split(",") if w.strip()
        ]


config = Config()

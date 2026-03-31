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
    
    # AI Engine
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENCLAW_API_BASE = os.getenv("OPENCLAW_API_BASE", "http://127.0.0.1:18789/v1")
    OPENCLAW_GATEWAY_TOKEN = os.getenv("OPENCLAW_GATEWAY_TOKEN", "")

    # Trading Risk Parameters
    TRADE_ALLOCATION_MODE = os.getenv("TRADE_ALLOCATION_MODE", "manual")
    MAX_TRADE_AMOUNT_USD = float(os.getenv("MAX_TRADE_AMOUNT_USD", "100.00"))
    MAX_SLIPPAGE_PERCENT = float(os.getenv("MAX_SLIPPAGE_PERCENT", "1.5"))

config = Config()

import os
import sys
import json
from dotenv import load_dotenv
from web3 import Web3
import requests

# Add current dir to path for local imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config import config

def verify_connection():
    print("=======================================")
    print("   TRADEBULL BOT: SYSTEM DIAGNOSTIC   ")
    print("=======================================")
    
    # 1. Polygon Check
    print("\n[1/3] Checking Polygon Connection...")
    rpc_url = config.WEB3_PROVIDER_URI.strip()
    print(f"[*] Testing RPC: {rpc_url[:30]}...")
    try:
        w3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={'timeout': 10}))
        if w3.is_connected():
            block = w3.eth.block_number
            print(f"✅ Connected to Polygon Mainnet!")
            print(f"[*] Current Block: {block}")
            
            if config.WEB3_PRIVATE_KEY and not config.WEB3_PRIVATE_KEY.startswith("INSERT"):
                account = w3.eth.account.from_key(config.WEB3_PRIVATE_KEY)
                print(f"[*] Wallet Address: {account.address}")
                balance = w3.from_wei(w3.eth.get_balance(account.address), 'ether')
                print(f"[*] Native POL Balance: {balance:.4f} POL")
        else:
            print("❌ Failed to connect to Polygon. Check your Alchemy URL.")
    except Exception as e:
        print(f"❌ Web3 Error: {e}")

    # 2. Polymarket CLOB V2 Check
    print("\n[2/3] Checking Polymarket CLOB V2 API...")
    try:
        from clob_v2_client import CLOB_V2_AVAILABLE, client_status, create_clob_client

        status = client_status()
        print(f"[*] SDK: {status.sdk} | host={status.host} | chain={status.chain_id}")
        print(f"[*] available={status.available} ready={status.ready} — {status.reason}")
        print(f"[*] collateral={config.CLOB_COLLATERAL} | mode={config.BOT_EXECUTION_MODE}")

        if not CLOB_V2_AVAILABLE:
            print("💡 py-clob-client-v2 not installed. Run 'pip install -r requirements.txt'")
        elif config.POLYMARKET_API_KEY and not config.POLYMARKET_API_KEY.startswith("INSERT"):
            client = create_clob_client(require_auth=True)
            if client:
                print("✅ Polymarket CLOB V2 Client Initialized!")
                print(f"[*] API Key Linked: {config.POLYMARKET_API_KEY[:8]}...")
            else:
                print("❌ CLOB V2 client factory returned None (check private key + L2 creds).")
        else:
            print("❌ Polymarket API keys are missing or invalid.")
    except ImportError:
        print("💡 py-clob-client-v2 not installed. Run 'pip install -r requirements.txt'")
    except Exception as e:
        print(f"❌ Polymarket Error: {e}")

    # 3. AI Engine Check (OpenAI/OpenClaw)
    print("\n[3/4] Checking AI Engine (OpenClaw/OpenAI)...")
    try:
        base_url = config.OPENCLAW_API_BASE
        api_key = config.OPENCLAW_GATEWAY_TOKEN

        env_token = os.getenv("OPENCLAW_GATEWAY_TOKEN", "").strip()
        if env_token:
            print(f"[*] Token source: .env file")
        elif api_key:
            print(f"[*] Token source: auto-discovered from openclaw.json")
        else:
            print("❌ OpenClaw gateway not configured.")
            print("   Set OPENCLAW_GATEWAY_TOKEN in .env, or ensure .openclaw_local/openclaw.json exists.")

        if base_url and api_key:
            url = f"{base_url}/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "x-openclaw-device": "829dde79a47900e1f64510195d069c159ca4601dafcab8c15d5265319492429b",
                "x-openclaw-role": "operator"
            }
            payload = {
                "model": "openclaw:main",
                "messages": [{"role": "user", "content": "Health check"}],
                "max_tokens": 5
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=10)
            if resp.status_code == 200:
                print(f"✅ OpenClaw AI Gateway Online (Base: {base_url})")
            else:
                print(f"❌ OpenClaw Error: {resp.status_code} - {resp.text[:200]}")
    except Exception as e:
        print(f"❌ AI Engine Error: {e}")

    # 4. Risk Safeguards
    print("\n[4/4] Risk Safeguards Active...")
    print(f"  🛡️  Daily Loss Limit:           {config.DAILY_LOSS_LIMIT_PCT}% of equity")
    print(f"  🛡️  Session Drawdown Halt:       {config.SESSION_DRAWDOWN_HALT_PCT}% of equity")
    print(f"  🛡️  Max Trades Per Hour:          {config.MAX_TRADES_PER_HOUR}")
    print(f"  🛡️  Absolute Max Single Trade:    ${config.ABSOLUTE_MAX_SINGLE_TRADE_USD}")
    print(f"  🛡️  Exchange Fee Rate:            {config.EXCHANGE_FEE_RATE*100:.2f}%")
    print(f"  🛡️  Kelly Fraction Hard Cap:      50% (half-Kelly)")
    print(f"  🛡️  OpenClaw Max Retries:         {config.OPENCLAW_MAX_RETRIES}")
    print(f"  🛡️  OpenClaw Max Backoff:         {config.OPENCLAW_MAX_RETRY_BACKOFF}s")
    print(f"  🛡️  Trade Allocation Mode:        {config.TRADE_ALLOCATION_MODE}")

    print("\n=======================================")
    print("       DIAGNOSTIC COMPLETE            ")
    print("=======================================")

if __name__ == "__main__":
    verify_connection()

import os
import sys
import json
from dotenv import load_dotenv
from web3 import Web3
from openai import OpenAI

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

    # 2. Polymarket CLOB Check
    print("\n[2/3] Checking Polymarket CLOB API...")
    try:
        from py_clob_client.client import ClobClient
        from py_clob_client.clob_types import ApiCreds
        from py_clob_client.constants import POLYGON
        
        if config.POLYMARKET_API_KEY and not config.POLYMARKET_API_KEY.startswith("INSERT"):
            client = ClobClient(
                "https://clob.polymarket.com",
                key=config.WEB3_PRIVATE_KEY,
                chain_id=POLYGON,
                creds=ApiCreds(
                    api_key=config.POLYMARKET_API_KEY,
                    api_secret=config.POLYMARKET_API_SECRET,
                    api_passphrase=config.POLYMARKET_API_PASSPHRASE
                )
            )
            # Try to fetch something simple like orders or balance
            # For this test, we just check if the client initialized
            print("✅ Polymarket CLOB Client Initialized!")
            print(f"[*] API Key Linked: {config.POLYMARKET_API_KEY[:8]}...")
        else:
            print("❌ Polymarket API keys are missing or invalid.")
    except ImportError:
        print("💡 py-clob-client not installed. Run 'pip install -r requirements.txt'")
    except Exception as e:
        print(f"❌ Polymarket Error: {e}")

    # 3. AI Engine Check (OpenAI/OpenClaw)
    print("\n[3/3] Checking AI Engine (OpenClaw/OpenAI)...")
    try:
        base_url = config.OPENCLAW_API_BASE if config.OPENCLAW_API_BASE else None
        api_key = config.OPENCLAW_GATEWAY_TOKEN if config.OPENCLAW_API_BASE else config.OPENAI_API_KEY
        
        # Test using the standard OpenAI client first
        client = OpenAI(
            api_key=api_key if api_key else "local-token",
            base_url=base_url,
            default_headers={
                "x-openclaw-device": "829dde79a47900e1f64510195d069c159ca4601dafcab8c15d5265319492429b",
                "x-openclaw-role": "operator"
            }
        ) if api_key or base_url else None
        model_name = "openclaw:main" if config.OPENCLAW_API_BASE else "gpt-4o-mini"
        
        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": "Hello bot"}],
                max_tokens=5
            )
            print(f"✅ AI Engine Online! (Base: {base_url if base_url else 'OpenAI Default'})")
        except Exception as e:
            if "forbidden" in str(e).lower() or "scope" in str(e).lower():
                print(f"💡 Standard Client failed ({e}). Trying Direct Bridge...")
                # Fallback to direct HTTP request to bypass client-side header issues
                import requests
                url = f"{base_url}/chat/completions" if base_url else "https://api.openai.com/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "x-openclaw-device": "829dde79a47900e1f64510195d069c159ca4601dafcab8c15d5265319492429b",
                    "x-openclaw-role": "operator"
                }
                payload = {
                    "model": model_name,
                    "messages": [{"role": "user", "content": "Hello bot"}],
                    "max_tokens": 5
                }
                resp = requests.post(url, headers=headers, json=payload, timeout=10)
                if resp.status_code == 200:
                    print(f"✅ AI Engine Online via Direct Bridge!")
                else:
                    print(f"❌ AI Engine Error: {resp.status_code} - {resp.text}")
            else:
                raise e
    except Exception as e:
        print(f"❌ AI Engine Error: {e}")

    print("\n=======================================")
    print("       DIAGNOSTIC COMPLETE            ")
    print("=======================================")

if __name__ == "__main__":
    verify_connection()

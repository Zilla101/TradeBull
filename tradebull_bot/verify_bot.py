import os
import sys

from dotenv import load_dotenv
from web3 import Web3

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
load_dotenv()

from config import config
from ai_engine import get_ai_engine


def verify_connection():
    print("=======================================")
    print("   TRADEBULL BOT: SYSTEM DIAGNOSTIC")
    print("=======================================")

    # 1. Polygon Check
    print("\n[1/3] Checking Polygon Connection...")
    rpc_url = (config.WEB3_PROVIDER_URI or "").strip()
    if not rpc_url:
        print("❌ WEB3_PROVIDER_URI empty")
    else:
        print(f"[*] Testing RPC: {rpc_url[:40]}...")
        try:
            w3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 10}))
            if w3.is_connected():
                block = w3.eth.block_number
                print("✅ Connected to Polygon")
                print(f"[*] Current Block: {block}")
                if config.WEB3_PRIVATE_KEY and not config.WEB3_PRIVATE_KEY.startswith(
                    "INSERT"
                ):
                    account = w3.eth.account.from_key(config.WEB3_PRIVATE_KEY)
                    print(f"[*] Wallet: {account.address}")
                    balance = w3.from_wei(w3.eth.get_balance(account.address), "ether")
                    print(f"[*] Native POL: {balance:.4f}")
            else:
                print("❌ Failed to connect to Polygon.")
        except Exception as e:
            print(f"❌ Web3 Error: {e}")

    # 2. Polymarket CLOB Check
    print("\n[2/3] Checking Polymarket CLOB API...")
    try:
        from py_clob_client.client import ClobClient
        from py_clob_client.clob_types import ApiCreds

        if config.POLYMARKET_API_KEY and not config.POLYMARKET_API_KEY.startswith(
            "INSERT"
        ):
            kwargs = {
                "host": "https://clob.polymarket.com",
                "chain_id": 137,
            }
            if config.WEB3_PRIVATE_KEY:
                kwargs["key"] = config.WEB3_PRIVATE_KEY
            try:
                kwargs["creds"] = ApiCreds(
                    api_key=config.POLYMARKET_API_KEY,
                    api_secret=config.POLYMARKET_API_SECRET,
                    api_passphrase=config.POLYMARKET_API_PASSPHRASE,
                )
            except Exception:
                pass
            # Host positional for older clients
            try:
                client = ClobClient(
                    "https://clob.polymarket.com",
                    key=config.WEB3_PRIVATE_KEY or None,
                    chain_id=137,
                    creds=ApiCreds(
                        api_key=config.POLYMARKET_API_KEY,
                        api_secret=config.POLYMARKET_API_SECRET,
                        api_passphrase=config.POLYMARKET_API_PASSPHRASE,
                    )
                    if config.WEB3_PRIVATE_KEY
                    else None,
                )
                _ = client
            except Exception as e:
                print(f"[*] Client init note: {e}")
            print("✅ Polymarket credentials present")
            print(f"[*] API Key: {config.POLYMARKET_API_KEY[:8]}...")
        else:
            print("❌ Polymarket API keys missing")
    except ImportError:
        print("💡 py-clob-client not installed. pip install -r requirements.txt")
    except Exception as e:
        print(f"❌ Polymarket Error: {e}")

    # 3. Google GenAI (Gemini)
    print("\n[3/3] Checking Google GenAI (Gemini)...")
    key = config.GEMINI_API_KEY or config.GOOGLE_API_KEY
    if not key:
        print("⚠️  No GEMINI_API_KEY / GOOGLE_API_KEY — bot runs quant-only")
    else:
        print(f"[*] Model: {config.GEMINI_MODEL}")
        print(f"[*] Key: {key[:6]}…")
        engine = get_ai_engine()
        if engine.ping():
            print("✅ Gemini online")
        else:
            print("❌ Gemini ping failed — check key / model / network")

    print("\n=======================================")
    print("       DIAGNOSTIC COMPLETE")
    print("=======================================")


if __name__ == "__main__":
    verify_connection()

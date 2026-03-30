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
    
    # 1. Alchemy / Polygon Check
    print("\n[1/3] Checking Polygon (Alchemy)...")
    try:
        w3 = Web3(Web3.HTTPProvider(config.WEB3_PROVIDER_URI))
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

    # 3. AI Engine Check (OpenAI)
    print("\n[3/3] Checking AI Engine (OpenAI)...")
    try:
        client = OpenAI(api_key=config.OPENAI_API_KEY)
        # Mock a tiny request
        response = client.chat.completions.create(
            model="gpt-4o-mini", # Tiny model for cheap test
            messages=[{"role": "user", "content": "Hello bot"}],
            max_tokens=5
        )
        print("✅ OpenAI Engine Online!")
    except Exception as e:
        print(f"❌ OpenAI Error: {e}")

    print("\n=======================================")
    print("       DIAGNOSTIC COMPLETE            ")
    print("=======================================")

if __name__ == "__main__":
    verify_connection()

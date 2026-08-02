import os
import sys
from dotenv import load_dotenv

# Set encoding for Windows CLI
os.environ["PYTHONIOENCODING"] = "utf-8"
load_dotenv()

print("--- DEBUGGING PY-CLOB-CLIENT-V2 IMPORT ---")
try:
    from py_clob_client_v2 import ApiCreds, ClobClient, MarketOrderArgs, OrderType, Side
    from clob_v2_client import (
        CLOB_V2_AVAILABLE,
        POLYGON_MAINNET,
        client_status,
        create_clob_client,
    )

    print("✅ Main V2 imports successful")
    print(f"✅ CLOB_V2_AVAILABLE={CLOB_V2_AVAILABLE}")

    import requests
    import web3
    import eth_account

    print("✅ Dependency imports successful")

    # Init with mock keys (does not hit the network for construction)
    client = ClobClient(
        host="https://clob.polymarket.com",
        key="0x" + "0" * 64,
        chain_id=POLYGON_MAINNET,
        creds=ApiCreds(
            api_key="key",
            api_secret="secret",
            api_passphrase="pass",
        ),
    )
    print("✅ V2 Client initialization successful")
    print(f"✅ MarketOrderArgs / Side / OrderType ready: {MarketOrderArgs}, {Side.BUY}, {OrderType.FOK}")

    status = client_status()
    print(f"[*] Factory status: available={status.available} ready={status.ready} — {status.reason}")

    # Factory should refuse require_auth without real creds
    live = create_clob_client(require_auth=True)
    print(f"[*] create_clob_client(require_auth=True) -> {type(live).__name__ if live else None}")

except ImportError as e:
    print(f"❌ ImportError: {e}")
    import traceback

    traceback.print_exc()
    sys.exit(1)
except Exception as e:
    print(f"❌ Other Error: {type(e).__name__}: {e}")
    import traceback

    traceback.print_exc()
    sys.exit(1)

print("\n--- DEBUGGING OPENAI PROXIES ERROR ---")
print("Skipping OpenAI debug check (OpenClaw-only mode).")
print("\n✅ debug_deps.py completed.")

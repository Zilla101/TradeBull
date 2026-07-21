"""
Derive Polymarket CLOB (L2) API credentials from your wallet private key.

Usage:
  cd tradebull_bot
  .\\.venv\\Scripts\\activate
  python derive_poly_keys.py

Reads WEB3_PRIVATE_KEY from .env (or prompts if missing).
Prints POLYMARKET_API_KEY / SECRET / PASSPHRASE ready to paste into .env.

IMPORTANT:
  - These are USER trading credentials (L2), NOT Builder keys from the website UI.
  - Never commit the printed secrets. Never share them.
  - Keep TRADE_ALLOCATION_MODE=manual until you intend live orders.
"""

from __future__ import annotations

import getpass
import os
import sys

from dotenv import load_dotenv

HOST = "https://clob.polymarket.com"
CHAIN_ID = 137  # Polygon mainnet


def _normalize_key(raw: str) -> str:
    key = (raw or "").strip().strip('"').strip("'")
    if not key:
        return ""
    if not key.startswith("0x"):
        key = "0x" + key
    return key


def main() -> int:
    load_dotenv(override=True)

    print("=" * 56)
    print("  TradeBull — Derive Polymarket CLOB API Keys")
    print("=" * 56)
    print(f"Host:  {HOST}")
    print(f"Chain: {CHAIN_ID} (Polygon)")
    print()

    pk = _normalize_key(os.getenv("WEB3_PRIVATE_KEY", ""))
    if not pk or pk in ("0x", "0xyour_private_key_here"):
        print("[*] WEB3_PRIVATE_KEY not set in .env")
        print("    Paste your Polygon wallet private key (input hidden):")
        try:
            typed = getpass.getpass("WEB3_PRIVATE_KEY: ")
        except Exception:
            typed = input("WEB3_PRIVATE_KEY: ")
        pk = _normalize_key(typed)

    if not pk or len(pk) < 10:
        print("[ERROR] No private key provided.")
        return 1

    try:
        from eth_account import Account
        from py_clob_client.client import ClobClient
    except ImportError as e:
        print(f"[ERROR] Missing dependency: {e}")
        print("        Run: pip install -r requirements.txt")
        return 1

    try:
        acct = Account.from_key(pk)
        address = acct.address
    except Exception as e:
        print(f"[ERROR] Invalid private key: {e}")
        return 1

    print(f"[+] Wallet address: {address}")
    print("[*] Creating/deriving L2 API credentials (may prompt network)...")

    try:
        client = ClobClient(HOST, key=pk, chain_id=CHAIN_ID)
        # Prefer create_or_derive; fall back to older method names if needed
        if hasattr(client, "create_or_derive_api_creds"):
            creds = client.create_or_derive_api_creds()
        elif hasattr(client, "create_or_derive_api_key"):
            creds = client.create_or_derive_api_key()
        else:
            print("[ERROR] py-clob-client has no create_or_derive method.")
            return 1
    except Exception as e:
        print(f"[ERROR] Failed to derive credentials: {e}")
        print()
        print("Tips:")
        print("  - Confirm the key is a Polygon EOA private key")
        print("  - Confirm network access to clob.polymarket.com")
        print("  - Do NOT use Builder keys from the website profile")
        return 1

    # Support both attribute and dict-like shapes
    api_key = getattr(creds, "api_key", None) or getattr(creds, "key", None)
    api_secret = getattr(creds, "api_secret", None) or getattr(creds, "secret", None)
    api_pass = getattr(creds, "api_passphrase", None) or getattr(
        creds, "passphrase", None
    )
    if isinstance(creds, dict):
        api_key = api_key or creds.get("apiKey") or creds.get("api_key")
        api_secret = api_secret or creds.get("secret") or creds.get("api_secret")
        api_pass = api_pass or creds.get("passphrase") or creds.get("api_passphrase")

    if not api_key or not api_secret or not api_pass:
        print(f"[ERROR] Unexpected creds shape: {creds!r}")
        return 1

    print()
    print("=" * 56)
    print("  PASTE THESE INTO tradebull_bot/.env")
    print("=" * 56)
    print(f"WEB3_PRIVATE_KEY={pk}")
    print(f"POLYMARKET_API_KEY={api_key}")
    print(f"POLYMARKET_API_SECRET={api_secret}")
    print(f"POLYMARKET_API_PASSPHRASE={api_pass}")
    print("=" * 56)
    print()
    print("Optional write to .env? (y/N) — will upsert the four lines above")
    try:
        ans = input("> ").strip().lower()
    except EOFError:
        ans = "n"

    if ans in ("y", "yes"):
        env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
        _upsert_env(
            env_path,
            {
                "WEB3_PRIVATE_KEY": pk,
                "POLYMARKET_API_KEY": api_key,
                "POLYMARKET_API_SECRET": api_secret,
                "POLYMARKET_API_PASSPHRASE": api_pass,
            },
        )
        print(f"[+] Updated {env_path}")
        print("[!] Keep TRADE_ALLOCATION_MODE=manual until ready for live orders.")
    else:
        print("[*] Skipped writing .env — copy the lines manually.")

    print()
    print("Next:")
    print("  python verify_bot.py")
    print("  python run_demo.py --once")
    return 0


def _upsert_env(path: str, values: dict) -> None:
    lines: list[str] = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()

    keys_done = set()
    out: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            out.append(line)
            continue
        k = stripped.split("=", 1)[0].strip()
        if k in values:
            out.append(f"{k}={values[k]}")
            keys_done.add(k)
        else:
            out.append(line)

    for k, v in values.items():
        if k not in keys_done:
            out.append(f"{k}={v}")

    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out).rstrip() + "\n")


if __name__ == "__main__":
    sys.exit(main())

import time
from config import config

try:
    from py_clob_client.client import ClobClient, ClobAuth
    from py_clob_client.constants import POLYGON
    from py_clob_client.clob_types import MarketOrderArgs, OrderType
    from py_clob_client.order_builder.constants import BUY
except ImportError:
    ClobClient = None
    BUY = "BUY"
    OrderType = None

class TradeExecutor:
    def __init__(self):
        self.mode = config.TRADE_ALLOCATION_MODE
        self.client = None
        
        # Initialize official Polymarket Client if keys are present
        if config.WEB3_PRIVATE_KEY and config.POLYMARKET_API_KEY:
            try:
                # CTF Exchange setup for Web3 execution
                host = "https://clob.polymarket.com"
                chain_id = POLYGON
                
                # Derive L2 keys using L1 wallet
                self.client = ClobClient(
                    host,
                    key=config.WEB3_PRIVATE_KEY,
                    chain_id=chain_id,
                    creds=ClobAuth(
                        api_key=config.POLYMARKET_API_KEY,
                        api_secret=config.POLYMARKET_API_SECRET,
                        api_passphrase=config.POLYMARKET_API_PASSPHRASE
                    )
                )
                print("[+] TradeExecutor initialized with Live CTF Web3 Access.")
            except Exception as e:
                print(f"[ERROR] Failed to init ClobClient: {e}")
                self.client = None

    def execute_trade(self, analysis: dict, event_title: str):
        decision = analysis.get("decision")
        if decision not in ["BUY_YES", "BUY_NO"]:
            return

        amount   = config.MAX_TRADE_AMOUNT_USD
        token_id = analysis.get("yes_token_id") if decision == "BUY_YES" else analysis.get("no_token_id")

        # ── Sprint 3: Guard against missing token ID ──────────────────────────
        if not token_id:
            print(f"[SKIP] {decision} on '{event_title[:40]}' — token_id is None. Market data incomplete.")
            return
        
        print("\n===============================")
        print("      EXECUTING TRADE          ")
        print("===============================")
        print(f"Event:  {event_title}")
        print(f"Action: {decision} | Token: {token_id}")
        print(f"Amount: ${amount}")
        
        if self.mode == "manual":
            print("[INFO] Bot is in MANUAL mode. Trade aborted.")
            return

        if not self.client:
            print("[WARN] ClobClient is offline. (Simulation Only)")
            return
            
        try:
            # 1. Prepare Market Order Arguments
            # amount for BUY is the USDC to spend
            order_args = MarketOrderArgs(
                token_id=token_id,
                amount=float(amount),
                side=BUY
            )
            
            # 2. Create and Sign Order
            # For EOA wallets (standard private keys), we use FOK or FAK
            signed_order = self.client.create_market_order(order_args)
            
            # 3. Post Signed Order
            resp = self.client.post_order(signed_order, OrderType.FOK)
            
            if resp.get("success"):
                print(f"[SUCCESS] Order Confirmed! ID: {resp.get('orderID')}")
            else:
                print(f"[REJECTED] Exchange Error: {resp.get('errorMsg')}")
                
            print("===============================\n")
            
        except Exception as e:
            print(f"[ERROR] CTF Routing failed: {e}")

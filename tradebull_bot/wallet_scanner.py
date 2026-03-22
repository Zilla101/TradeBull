from web3 import Web3
from config import config

class WalletScanner:
    def __init__(self):
        self.w3 = Web3(Web3.HTTPProvider(config.WEB3_PROVIDER_URI))

    def scan_wallet(self, address: str):
        print(f"\n--- SCANNING WALLET: {address} ---")
        if not self.w3.is_connected():
            print("[WARN] Web3 is not connected. RPC might be down or URI is empty.")
            return

        is_valid = self.w3.is_address(address)
        print(f"Valid Address: {is_valid}")
        
        if is_valid:
            try:
                checksum_address = self.w3.to_checksum_address(address)
                balance_wei = self.w3.eth.get_balance(checksum_address)
                balance_eth = self.w3.from_wei(balance_wei, 'ether')
                print(f"Network Balance: {balance_eth:.4f} ETH")
            except Exception as e:
                print(f"[ERROR] Failed to fetch balance: {e}")
        print("-----------------------------------")

if __name__ == "__main__":
    test_addr = "0x742d35Cc6634C0532925a3b8D4C9f5Ba1234abcd"
    scanner = WalletScanner()
    scanner.scan_wallet(test_addr)

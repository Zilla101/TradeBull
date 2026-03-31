from web3 import Web3
import os
from dotenv import load_dotenv

load_dotenv()

def test():
    rpc = os.getenv("WEB3_PROVIDER_URI")
    print(f"Testing RPC: {rpc}")
    w3 = Web3(Web3.HTTPProvider(rpc))
    print(f"Connected: {w3.is_connected()}")
    if w3.is_connected():
        print(f"Current Block: {w3.eth.block_number}")
        address = "0xE101C217F5eAB27f6a27AccfDC801c25d0b431a2"
        balance = w3.eth.get_balance(address)
        print(f"Balance for {address}: {w3.from_wei(balance, 'ether')} POL")

if __name__ == "__main__":
    test()

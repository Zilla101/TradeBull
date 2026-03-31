import time
import sys
from demo_runner import DemoRunner

def main():
    print("\n" + "="*50)
    print("   TRADEBULL PRO: PERPETUAL LIVE DEMO MODE   ")
    print("="*50)
    print("[*] Dashboard: dashboard/index.html")
    print("[*] Mode: High-Fidelity Quantitative Study")
    print("[*] Initial Capital: $1,000.00")
    print("="*50 + "\n")

    demo = DemoRunner()
    
    try:
        # Eternal loop for the user to watch the dashboard
        while True:
            demo.run_market_study_session()
            print("\n[*] Waiting for next study pulse (5s)...")
            time.sleep(5)
    except KeyboardInterrupt:
        print("\n[!] Demo Stopped by User.")

if __name__ == "__main__":
    main()

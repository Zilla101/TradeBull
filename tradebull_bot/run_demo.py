import time
import sys

from demo_runner import DemoRunner
from config import config


def main():
    print("\n" + "=" * 50)
    print("   TRADEBULL PRO: PAPER TRADING DEMO")
    print("=" * 50)
    print("[*] Dashboard: dashboard/index.html")
    print("[*] Mode: Quant study (arb + 35c hunt + Kelly)")
    print(f"[*] Initial Capital: ${config.DEMO_INITIAL_BALANCE:,.2f}")
    print(f"[*] Scan interval: {config.SCAN_INTERVAL_SECONDS}s")
    print(f"[*] Confidence ≥ {config.CONFIDENCE_THRESHOLD:.0%}")
    print("=" * 50 + "\n")

    # Optional: single-shot mode for CI / quick verify
    once = "--once" in sys.argv

    demo = DemoRunner()

    try:
        while True:
            demo.run_market_study_session()
            if once:
                print("[*] --once complete. Exiting.")
                break
            print(
                f"\n[*] Waiting for next pulse ({config.SCAN_INTERVAL_SECONDS}s)... "
                f"(Ctrl+C to stop)"
            )
            time.sleep(config.SCAN_INTERVAL_SECONDS)
    except KeyboardInterrupt:
        print("\n[!] Demo stopped by user.")
        demo.save_logs()


if __name__ == "__main__":
    main()

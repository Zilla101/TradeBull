"""CLI: backfill resolved outcomes and print hit-rate / Brier."""

from resolution_feed import get_resolution_feed


def main():
    feed = get_resolution_feed()
    print("Fetching recent resolved markets...")
    n = len(feed.fetch_recent_resolved(100))
    print(f"  cached/parsed: {n}")
    print("Backfill quant_log.jsonl...")
    print(" ", feed.backfill_quant_log())
    print("Score:")
    sc = feed.score_log()
    for k, v in sc.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()

# Analysis E — barbotine (nelso0/barbotine-scalping-bot)

Clone: `TradeBull-Research/barbotine` · Remote: `https://github.com/nelso0/barbotine-scalping-bot` · MIT © 2023 nelso · single grafted commit `083143e`

## Verdict (TL;DR)

> [!CAUTION]
> **Documentation-only repo with zero source code and zero documented techniques.** The entire tree is `LICENSE` + a 9-line `README.md` that literally says "⚠️ The code isn't in this repo ⚠️" and links to barbotine.xyz. There are **no order-book-intelligence concepts documented anywhere** to extract — the repo documents nothing but its own missing code. Flagged **documentation-only** as requested; nothing is adoptable, testable, or verifiable.

## Evidence (complete inventory)

| Path | Size | Content |
|---|---|---|
| `README.md` | 9 lines | Warning banner that code isn't in the repo; one external link to barbotine.xyz |
| `LICENSE` | MIT | Standard MIT text, © 2023 nelso |
| `.git/` | — | Shallow clone; tree contains only the two files above (verified via `git ls-tree`) |

- **No source code:** no `.mq5/.mqh/.py/.cs` — verified by `find` + git tree listing.
- **No docs, no wiki, no comments about strategy:** nothing beyond the 9-line README.
- **barbotine.xyz:** not indexed by search engines; no reviews, no documentation snapshot, no GitHub Pages/other repo references found. The project behind it is **unverifiable** — treat any claims about it (order-book intelligence, scalping performance) as unsourced marketing. Unknown-provenance trading bots are a common scam vector.

## Technique extraction table (as requested)

| Technique | File | Algorithm | How it works | Problem solved | BTC/XAU suitability | Complexity | Failure modes | Testability | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| *(none)* | — | — | — | — | — | — | — | — | **REJECT (vacuously)** |

There are no techniques to assess. An empty extraction table is the accurate finding, not an omission.

## Recommendation

1. Do not pursue barbotine.xyz or install/enable anything from it — no code, no docs, no verifiable track record.
2. If order-book/DOM intelligence is desired for BTCUSD/XAUUSD scalping, it must come from MT5-native data instead: `MarketBookGet`/`OnBookEvent` (exchange depth), bid/ask spread dynamics, or tick-volume proxies — all implementable natively in TradeBullScalper.mq5 and backtestable on real ticks. That would be a new feature, unrelated to this repo.
3. Overall repo verdict: **REJECT — documentation-only, zero extractable value.**

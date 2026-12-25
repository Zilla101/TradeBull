---
trigger: always_on
description: TradeBull Phase 1 research rules and handover entry
---

# TradeBull research rules

Read `HANDOVER.md`, `ANTIGRAVITY.md`, `TradeBull Scalper/lab/final237/protocol.md` and `TradeBull Scalper/lab/final237/RESULTS237.md` before any change.

- Stay in Phase 1. Offline research only on Exness BTCUSDm and XAUUSDm.
- Leave MT5, Algo Trading, accounts, exposure and the order-capable v2.27 EA untouched. No orders, no deployment, no martingale, no lot increase.
- Keep gold v2.30 as the frozen control. Never refit `final235/models.json`.
- The v2.37 protocol is frozen: 16 BTC exit variants, fixed pass rule. Do not add variants or change the rule after seeing results. Do not hand-edit result tables; regenerate them from code.
- Write new outputs only under `TradeBull Scalper/lab/final237/`. Never overwrite historical folders.
- Training (`prior03, prior06–prior12`) and validation (`public01–public08`) need BTC quote caches that are not in Git. The protocol forbids new downloads. Ask Darell before fetching old archives.
- Fresh holdout `fresh09–fresh11` (Sep–Nov 2026) is SEALED. Do not open, read or score it until Darell gives separate approval.
- No promotion of BTC. Report failures and limitations honestly.
- Do not commit, push, merge or deploy without Darell's approval.

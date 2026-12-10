# Dastarkhwan AI — Hour 0–2 Contract Pack (drop into repo root)

## v2 — 2026-12-10 evening, freeze THIS shape (supersedes v1 sent earlier today)
Updated after the novelty-rules audit + 12-module triage, before anyone builds against v1:
- Seed/menu: every item now has `type`, `aliases[]` (Urdu/Roman/English), `tags[]` (halal/veg), `prep_time_minutes`. Added `pepsi_345ml`, `sevenup_345ml` (ids follow existing `coke_345ml`) and **`deal_2`** (Rs 999, slots main/drink/side with `price_delta`). Top-level `rules`: cancel/change only placed/accepted, qty cap 20, cart cap Rs 50,000, PK phone pattern + masked read-back, fallback ladder (clarify → 2–3 options → handoff, max 2 failed clarifications), always-read-back list, ETA formula.
- **Breaking vs v1:** cart-line `modifiers` is now an object (`{"spice_level":"mild"}`), not a list. Cart lines also carry `selections{}` (deal slots) and `person_label` (group ordering, optional).
- Chat response adds `handoff_reason`, `clarification_count`, `eta_minutes`, `scheduled_for`, `recovered_session`, `evaluation{passed,mismatches[]}`. Orders add `can_cancel/can_change` (backend computes from status — UI only hides buttons), `phone_masked`, `kitchen_summary` for deals. Reservations add `starts_at` (ISO +05:00) + `readback` string.
- New fixtures/endpoints: `chat_deal.json` (mock returns it on "deal 2"), `POST /orders/{id}/cancel`, `POST /feedback`, `GET /admin/analytics` (predefined aggregates only — no NL-SQL).
- Scenarios 10 → **20**: S11 Urdu-script alias, S12 "do" ambiguity, S13 "ji" ambiguity, S14 deal substitution (Rs 1,049), S15 missing deal slot, S16 kal 8 baje read-back, S17 big-order limit, S18 veg filter, S19 fallback ladder, S20 cancel window. T extends 20 → 30.
- Verified: mock + `test_contracts.sh` all green 2026-12-10 (menu asserts deal/aliases/tags/prep_time; deal chat asserts selections+total+evaluation; all scenario cart ids exist in seed). Demo totals unchanged: karahi half + 2 naan = Rs 1,575.
- Still your call before freeze: 5% tax placeholder and menu ids (unchanged from v1).

Prepared 2026-12-10 evening PKT from `Integration_Plan_3Days_Independent.md`. PSL is parked; this is the no-PSL 3-day core. Purpose: Shahbaz commits this first, then **nobody waits for anybody**.

## What's inside
- `contracts/fixtures/*.json` — one example response per endpoint (menu, chat order/clarify/handoff, order confirm/status, admin queue, admin patches, reservations). F/H/A build against these exact field names.
- `data/seed_menu.json` — **dummy** 15-item menu (incl. deal_2). Shahbaz (QA) may add items/deals/aliases, but existing ids AND prices stay frozen unless the same PR also updates every fixture/scenario total that uses them — otherwise the Rs 1,575 / Rs 1,049 demo totals silently break. `seekh_kebab` is `available:false` on purpose for the sold-out demo. Tax = 5% **placeholder**, rounded to nearest rupee — confirm real rate before demo, totals in fixtures/scenarios assume it.
- `eval/scenarios.json` — 20 starter benchmark scenarios (T extends to 30, same format). Includes sold-out substitution, allergy block (kheer/tree_nuts → empty cart), ambiguous-size clarify, and vague-confirmation-must-not-place-order. `expected_total` includes the 5% placeholder tax.
- `mock_server.py` — zero-dependency mock backend. `python3 mock_server.py` → `http://localhost:8000`. CORS open for Next.js. `/chat` returns handoff fixture on complaint/help, clarify fixture on bare "karahi chahiye", else the demo cart (1 karahi half + 2 naan = Rs 1,575).
- `test_contracts.sh` — curl smoke test for every endpoint against the mock (later: same script against the real backend).

## Who uses what tonight (web-only, roles final 2026-12-10)
- **Shahbaz (lead + QA):** commit this pack + team docs first, invite everyone. QA/data/evaluation/report (seed, scenarios 20 → 30, benchmark, failure log, slides, demo script) + supervision/merges. No mobile/Flutter.
- **Abdullah (agent/backend):** real FastAPI/LangGraph in `backend/` behind these exact endpoints; test with `test_contracts.sh` + scenarios.
- **Hafiz Talal (voice):** `web/src/features/voice/` only — STT/TTS/barge-in. He does NOT call `/chat` himself in the integrated app: he hands the transcript to Faizan via `onTranscript(text, {interrupted})`, Faizan's chat sends it, and the `reply_text` comes back to Hafiz Talal to speak. (Solo testing against the mock directly is fine.)
- **Faizan (customer web):** `web/src/lib/api.ts` + `NEXT_PUBLIC_USE_MOCKS` flag; fixtures first, then mock, then real backend. Poll status every 3s. He is the single owner of the `POST /chat` call for both text and voice transcripts — one sender, no duplicate turns.
- **Ali Hamza (admin web):** `web/src/app/admin/` + own `web/src/lib/admin-api.ts` — kitchen queue, status, availability, reservations, handoff inbox, evaluation display, analytics. Builds on admin fixtures, independent of Faizan.

## /chat request (exact)
`POST /chat {session_id, message, channel: "text"|"voice", interrupted?: boolean}`
- `interrupted: true` = customer spoke over the agent (barge-in). If a confirmation was pending (`needs_confirmation`), Abdullah's agent must cancel that pending confirmation, handle the new message as a correction/addition, and read back again — never place the order on a half-heard yes.
- All 12 modules are in scope (working version of each): barge-in, session recovery, substitution, smart configuration, group ordering (`person_label`), scheduled + advance pickup ordering (`order_type: pickup`, `scheduled_for`, `pickup_code`, status scheduled→due_soon→preparing→ready_for_pickup→picked_up/cancelled/no_show, admin Advance Pickups board tracks completed vs pending, in-app reminder, no SMS), kitchen dashboard, workload ETA, staff handoff with approve/reject/modify + resume, post-call evaluator, feedback + failure analysis (`POST /feedback`, `GET /admin/failures`), owner analytics agent (`POST /admin/analytics/query`, predefined safe SQL only — LLM never writes raw SQL). Handoff action: `PATCH /admin/handoffs/{id}`.

## Freeze rules (from integration plan)
1. Contract change = Shahbaz updates fixture + mock + team docs + notifies all. Otherwise forbidden.
2. Blocked >30 min on someone? Build against mock/fixture, log it for the integration window.
3. Merge only at Day 1 / Day 2 evening integration windows; main must always demo.
4. Demo fallback order: real backend → mock server → fixtures in UI. Text path must work even if voice dies.
- Restaurant operations agent: recipe mapping per menu item, auto stock deduction on confirmed order, low-stock + expiry alerts, agent-drafted purchase orders (admin approves before any ordering), auto sold-out when ingredient finishes, wastage tracking, daily operations summary. Endpoints: `GET /admin/inventory`, `POST /admin/inventory/{id}/adjust`, `GET /admin/inventory/alerts`, `POST /admin/purchase-orders`, `PATCH /admin/purchase-orders/{id}`, `GET /admin/daily-summary`.

# Abdullah — AI Agent + Backend

You own the brain of the project. The customer speaks or types, your agent understands, builds the correct order, confirms it, and sends it to the kitchen. Keep it solid. Do not add extra features.

## Your responsibility

- Build the LangGraph agent
- Build the FastAPI backend
- Set up the database and load the menu seed
- Implement all the rules listed below in code
- Everyone else uses your API, so do not change the API contract

## Goal (by end of Day 2 — deadline is 2 days)

- A text order creates the correct cart
- On confirmation, the order is saved in the database
- The order appears in the admin kitchen queue
- A wrong or incomplete order never reaches the kitchen

## Your place in the repo

- Only the `backend/` folder is yours
- Branch: `feat/abdullah-agent`
- Read `contracts/` and `data/seed_menu.json`, do not change them
- If a contract change is unavoidable, tell Shahbaz first
- Send your work as a PR. Shahbaz will review and merge

## Agent flow

![Customer Order Verification Flow](Customer_Order_Verification_Flow.svg)

### Updated diagram code (customer agent + restaurant operations agent)

```mermaid
flowchart TD
    subgraph Customer["Customer side"]
        A[Voice / Text / Tap] --> B[Router<br/>order, menu, booking,<br/>advance pickup, status, complaint]
        B --> C[Order node]
        C --> D[Tools<br/>search menu + aliases, cart,<br/>deals, group person_label, total]
        D --> E{Verifier<br/>cart correct? allergy safe?<br/>config complete?}
        E -->|No / unclear| F[Clarify<br/>do / ji ambiguity, missing slot]
        F --> C
        E -->|Sold out| G[Substitution<br/>rank alternatives]
        G --> C
        E -->|Yes| H[Read back + confirm<br/>interrupt]
        H -->|Interrupted| C
        H -->|Confirmed| I[Save order<br/>pickup code if advance]
        B -->|Complaint / stuck| J[Handoff interrupt<br/>transcript + cart to staff]
        J -->|Staff approve / modify| C
    end

    subgraph Restaurant["Restaurant operations agent"]
        I --> K[Kitchen queue<br/>+ advance pickups board]
        I --> L[Deduct inventory<br/>by recipe]
        L --> M{Stock check}
        M -->|Low stock| N[Alert + draft<br/>purchase order]
        M -->|Finished / expired| O[Auto sold-out<br/>dishes blocked]
        M -->|OK| P[Continue]
        N --> Q{Admin approves?}
        Q -->|Yes| R[Order placed<br/>mark received = stock in]
        Q -->|No| P
        R --> P
        K --> S[Workload ETA<br/>pending orders + prep time]
        I --> T[Post-call evaluator<br/>transcript vs cart report]
        T --> U[Feedback + failure<br/>analysis]
        K --> V[Daily summary +<br/>owner analytics agent]
        U --> V
    end

    O --> D
    S --> H
```

## Agent state schema (use exactly this)

```python
state = {
  "session_id": str,
  "messages": [],
  "cart": [],              # [{item_id, qty, modifiers{}, selections{}}]
  "customer": {"name": None, "phone": None},
  "allergies": [],
  "intent": None,
  "clarification_count": 0,
  "needs_confirmation": False,
  "verification": {"passed": False, "mismatches": []},
  "handoff_reason": None,
}
```

## Tools you must build (8)

- `search_menu(query)` — match aliases: karahi / karhai / کڑاہی all return the same item
- `add_to_cart(item_id, qty, modifiers, selections)` — validate deal slots, allergy, and limits before adding
- `update_cart(...)` — change quantity, spice, or item; remove item
- `calculate_total()` — price, tax, and total from code only. The LLM must never invent a number
- `check_availability(item_id)` — if sold out, return close available options
- `book_table(name, phone, date, time, party_size)` — convert "kal 8 baje" into an exact date/time and read it back
- `get_order_status(order_id)` / `cancel_order(order_id)` — cancel only while placed/accepted
- `estimate_eta()` — estimate from pending orders and prep times

## Rules you must implement

- The LLM never invents a dish, price, or total. Every fact comes from the DB/tools
- Understand "do" from context: it can mean 2 or "give". If unsure, ask
- "ji" is not always yes. Confirmation needs a clear yes. A vague reply must never place an order
- Always read back: quantity, allergy, cancel, phone, total, date/time
- An allergy item must never enter the cart. Substitutions must also be allergy-safe
- If a deal slot is missing (for example drink), ask. Do not assume
- Max 20 of one item, max cart Rs 50,000. Above that, ask staff to confirm
- Validate phone in PK format, read it back, show it masked to admin
- After 2 failed clarifications, hand off to staff with transcript + cart
- If the session drops, the same cart must come back (checkpointer, keyed by session\_id)
- If `interrupted: true` arrives during a pending confirmation, cancel that confirmation, handle the new message as a correction/addition, and read back again

## API you must provide (contract v2 — do not change shapes)

- `GET /menu`
- `POST /chat` — `{session_id, message, channel, interrupted?}` → `{reply_text, cart, needs_confirmation, order_id, handoff, evaluation, eta_minutes}`
- `POST /orders/confirm`, `GET /orders/{id}`, `POST /orders/{id}/cancel`
- `POST /reservations`
- `GET /admin/queue`, `PATCH /admin/orders/{id}`, `PATCH /admin/menu/{id}`
- `GET /admin/reservations`, `GET /admin/analytics`
- Exact response shapes are in `contracts/fixtures/`. Return exactly those fields

## Database tables (keep it simple)

- `menu_items` — loaded from the seed file
- `orders`, `order_items`
- `reservations`
- `sessions` / checkpointer table
- `agent_traces` — log every turn; Shahbaz needs this for evaluation

## Model choice is yours

- Choose the LLM yourself. Check: tool calling works, it understands Urdu-English mix, it is fast, cost is low
- Keep a fallback: if the LLM fails, the agent must not crash — reply simply and offer handoff
- Write 2 lines in `backend/README.md` on what you chose and why

## Independence
- Your work does not depend on anyone. Start immediately against `data/seed_menu.json`, `contracts/fixtures/`, and Shahbaz's scenarios in `eval/scenarios.json` (repo root). If frontend is not ready, test with curl and `test_contracts.sh`.
- Deadline is **2 days**. If you are blocked more than 30 minutes, build against the mock/fixture and tell Shahbaz. Never wait.

## Day-by-day

- **Day 1:** FastAPI + DB + seed load. `/menu`, text order through `/chat`, verifier, all rules, substitution, handoff, session recovery, ETA, inventory deduction. Evening: Faizan, Talal and Hamza connect to your real API
- **Day 2 morning:** Finish remaining modules (group, advance pickup, evaluator, feedback/failures, analytics query, purchase orders). Run Shahbaz's scenarios from `eval/scenarios.json` in the repo root and fix failures
- **Day 2 afternoon:** Feature freeze. Bug fixes only, full demo rehearsal with the team. No new features

## How to test alone (wait for nobody)

- Run `test_contracts.sh` against your backend. All endpoints must be green
- Test these 5 by curl:
    - "2 chicken burger, ek spicy" → correct cart
    - "karhai chahiye" → agent asks: half or full?
    - "Deal 2 Pepsi ke sath" → correct selections and total
    - "mujhe peanuts se allergy hai" → unsafe item blocked
    - A vague "ji" must NOT place the order
- Run the cases in `eval/scenarios.json` and fix what fails

## Integration

- You do not touch anyone else's code, and nobody touches yours
- Day 1 evening: Faizan and Hafiz Talal switch from mock to your real API
- Day 2 morning: finish modules + scenarios pass. Day 2 afternoon: feature freeze, full demo rehearsal
- If you are late, everyone keeps working on mocks. No one is blocked

## Done checklist

- [ ] Text order works from greeting to confirmation
- [ ] Order appears in the admin queue
- [ ] All rules above are implemented
- [ ] `test_contracts.sh` is green
- [ ] README explains how to run the backend

## Additional modules (all 12 are in scope — your part)

Build the working version of each. Simple and correct beats fancy and broken.

- **Module 1 Barge-in:** if `interrupted: true`, cancel pending confirmation, apply correction/addition to state, read back again
- **Module 2 Session recovery:** LangGraph checkpointer in PostgreSQL, keyed by `session_id`. On reconnect return `recovered_session: true` + saved cart, ask customer to verify before submitting
- **Module 3 Substitution:** sold-out item → rank alternatives by same category, available, allergy-safe, nearest price (use tags/aliases metadata; embeddings optional if time). Offer 2 options, add only after customer approval
- **Module 4 Smart configuration:** required choices (size, spice, deal slots) must be collected and validated in code before cart add. Invalid/incomplete config never enters cart
- **Module 5 Group ordering:** every cart line carries `person_label` (Person 1, Person 2... or names). Support "Person 2 ka burger no mayo kar do" editing only that line. One combined total
- **Module 6 Scheduled ordering:** accept future date/time, normalize (kal 7 baje), check operating hours + availability, save with `scheduled_for`, read back exact date/time. Reminder = in-app status/banner (no SMS)
- **Module 7 Kitchen dashboard API:** queue + status endpoints for Hamza (already above), status history saved in DB
- **Module 8 Workload ETA:** `eta_minutes` from pending orders in queue + each item's `prep_time_minutes`. Tell customer delay before confirmation
- **Module 9 Staff handoff:** pause with LangGraph `interrupt()`, send summary + transcript + cart + reason to admin. Staff approve/reject/modify via `PATCH /admin/handoffs/{id}`, then resume with `Command(resume=...)`
- **Module 10 Post-call evaluator:** separate evaluation step after confirmation: reconstruct requested order from transcript, compare items/qty/modifiers with final cart, save report (`evaluation: {passed, mismatches[]}`), flag discrepancies to admin
- **Module 11 Feedback + failure analysis:** `POST /feedback` (rating + category), log every failure with category (wrong item, wrong qty, repeated clarification, API failure, disconnect, unresolved) in `agent_traces`. `GET /admin/failures` returns counts by category
- **Module 12 Owner analytics agent:** `POST /admin/analytics/query` — owner asks in plain language, you map to a safe predefined SQL query (most ordered, peak hours, cancellations, deal performance, average order value, popular combos), run it, answer only from real results. Never let the LLM write raw SQL

New endpoints: `PATCH /admin/handoffs/{id}`, `POST /feedback`, `GET /admin/failures`, `POST /admin/analytics/query`. Scheduled/group fields: `scheduled_for`, `person_label` on cart lines.

## Advance pickup orders

- Customer can book an order now and pick it up later, for example "kal 7 baje pickup karunga"
- Save it as `order_type: "pickup"`, `scheduled_for` = exact pickup date/time, plus a short `pickup_code` the customer shows at the counter
- Check operating hours and item availability for that time before confirming. Read back exact date/time + pickup code
- Pickup status flow: `scheduled → due_soon → preparing → ready_for_pickup → picked_up` (completed). Also `cancelled` and `no_show` if customer never comes
- Kitchen should start preparing so food is ready near pickup time: expose `start_preparing_at` = pickup time minus prep time/ETA
- `GET /admin/queue` must include advance pickups sorted by pickup time, with status, so admin can track completed vs pending
- Customer can cancel/change advance pickup only before `preparing` starts


## Restaurant operations agent (inventory + alerts)
The agent also works for the restaurant, not only the customer. It watches stock and operations, decides, acts on safe things itself, and asks a human before spending money.
- **Recipe mapping:** every menu item has ingredients, for example Chicken Burger = 1 bun + 1 chicken patty + 20g mayo. Store in seed/DB: `recipe: [{ingredient_id, qty}]`
- **Auto stock deduction:** when an order is confirmed, deduct its ingredients from inventory automatically. Cancelled order before preparing = stock goes back
- **Inventory table:** ingredient, unit (kg/pcs/litres), current stock, low-stock threshold, expiry date, supplier name
- **Low-stock detection:** after every deduction, check thresholds. Below threshold → create alert: "Chicken patties low: 8 left, normally 40/day, order 100"
- **Reorder suggestion:** agent calculates suggested quantity from recent daily usage + threshold, and drafts a purchase order. It does NOT order by itself — money decision needs admin approval (human for risk)
- **Auto sold-out:** ingredient finished → all dishes using it become unavailable automatically, customer agent stops selling them and offers substitutes. Stock added back → dishes available again
- **Expiry alerts:** ingredient expiring in 2 days → alert on dashboard. Expired → block its dishes until staff removes it
- **Wastage tracking:** staff records wastage (spoiled/dropped), agent deducts and includes it in failure/cost report
- **Daily operations summary:** end of day agent prepares: total orders, revenue, top dish, cancelled orders, low-stock list, wastage, feedback average. Shown on admin dashboard
- **Endpoints:** `GET /admin/inventory`, `POST /admin/inventory/{id}/adjust` (stock in/out/wastage), `GET /admin/inventory/alerts`, `POST /admin/purchase-orders` (agent draft), `PATCH /admin/purchase-orders/{id}` (admin approve/reject), `GET /admin/daily-summary`

# Tension ni leni bhai i Know deadline bht short ha and also i know ye mainly meri waja se hua to mazrat, but we can do it with unity InshAllah. Thanks for understanding , i will be very thankful to you, Sweet Abdullah , baqi jitna hojaye best ha baqi ma krlu ga i know apka thora zayada ha but isko ma mazeed divide ni krsaka kyu k agent flow to kisi aik ko complete banana parna tha for integral understanding. Additional modules extra ha wese krna to lazmi ha agar hogaya thk warna ma dekh lu ga. :) thanks for your patience :)
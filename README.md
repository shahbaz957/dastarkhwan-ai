# Dastarkhwan AI

**An agentic restaurant operating system for Urdu–English customers.**

Dastarkhwan AI lets customers order food by voice or text in natural Urdu–English mix, verifies every order before it reaches the kitchen, and helps the restaurant run its daily operations — kitchen queue, advance pickups, inventory, low-stock alerts, staff handoff, and owner analytics — from one system.

> **Core principle: LLM for language, code for truth, human for risk.**
> The language model understands and speaks. Tools and the database own every fact (menu, price, availability, totals). A human steps in only when something is risky, unclear, or involves spending money.

---

## The problem

Small restaurants in Pakistan lose orders and make mistakes every day:

- Customers speak Urdu–English mix ("do chicken burger do, ek spicy"), but most ordering systems expect clean English forms.
- Phone and counter orders are misheard: wrong quantity, wrong spice, missed allergy.
- Kitchen, counter, and owner work disconnected — nobody knows stock is finished until a customer orders it.
- Advance orders are written on paper and forgotten.

Dastarkhwan AI solves this with one agent that serves both sides: the customer placing the order, and the restaurant fulfilling it.

## What makes it agentic

This is not a chatbot wrapper. The agent runs a decision loop:

1. **Understands** the customer's intent (order, menu question, booking, advance pickup, status, complaint).
2. **Acts through tools** — searches the real menu, builds the cart, checks availability, calculates totals in code. It never invents a dish, price, or discount.
3. **Asks when unsure** — ambiguous words ("do" = 2 or "give", "ji" is not always yes), missing choices, and deal options trigger one clear clarification question.
4. **Verifies its own work** — a verifier checks the cart against the conversation before confirmation; a post-order evaluator re-checks the final order against the transcript.
5. **Pauses for humans** — confirmation, staff handoff, and purchase-order approval are explicit interrupts. The workflow resumes after the human decision.
6. **Remembers** — conversation and cart persist by session, so an interrupted customer can continue where they left off.
7. **Watches operations** — stock deduction, low-stock and expiry alerts, kitchen workload, and daily summaries happen automatically.

## Features

### Customer side
- Voice and text ordering in Urdu–English code-switch, with menu alias matching (karahi / karhai / کڑاہی → same item)
- Deals and combos with choices and substitutions (for example, Deal 2 with Pepsi instead of 7up)
- Smart configuration: required choices (size, spice, deal slots) collected before adding to cart
- Group ordering: items labelled per person, one combined total
- Advance pickup booking with exact date/time read-back and a pickup code
- Table reservations with normalized date/time ("kal 8 baje" → exact date and time)
- Allergy, diet, and spice handling enforced in code
- Order status tracking and early cancellation
- Voice interruption (barge-in): customer can speak over the agent to correct the order
- Session recovery after disconnection
- Feedback rating after the order

### Restaurant side
- Live kitchen dashboard with order status workflow
- Advance pickups board, tracked until picked up, cancelled, or no-show
- Inventory tracking with recipe-based automatic stock deduction
- Low-stock and expiry alerts with agent-drafted purchase orders (admin approves)
- Automatic sold-out when an ingredient finishes, with substitution offered to customers
- Kitchen workload-aware preparation time estimates
- Context-preserving staff handoff: transcript, cart, and reason, with approve / reject / modify and resume
- Post-order evaluation report for every order
- Feedback and failure analysis by category
- Owner analytics: plain-language questions answered from real database results
- Daily operations summary: orders, revenue, top dish, cancellations, wastage, low stock

## System architecture

```mermaid
flowchart LR
    subgraph Customer["Customer"]
        Voice[Voice<br/>STT + TTS + barge-in]
        Web[Customer web<br/>menu, chat, cart, status]
    end

    subgraph Agent["Agent and backend"]
        Router[LangGraph router]
        Tools[Tools<br/>menu, cart, booking,<br/>inventory, analytics]
        Verifier[Verifier + evaluator]
        Rules[Rules in code<br/>allergy, limits, availability]
        DB[(PostgreSQL<br/>menu, orders, inventory,<br/>sessions, traces)]
    end

    subgraph Restaurant["Restaurant"]
        Kitchen[Kitchen dashboard]
        Pickups[Advance pickups board]
        Inventory[Inventory + alerts<br/>+ purchase orders]
        Owner[Owner analytics<br/>+ daily summary]
    end

    Voice --> Web
    Web -->|POST /chat| Router
    Router --> Tools
    Tools --> DB
    Router --> Verifier
    Verifier --> Rules
    DB --> Kitchen
    DB --> Pickups
    DB --> Inventory
    DB --> Owner
```

## Agent flow

```mermaid
flowchart TD
    A[Customer message<br/>voice or text] --> B[Router<br/>order / menu / booking /<br/>advance pickup / status / complaint]
    B --> C[Order node]
    C --> D[Tools<br/>search menu, add to cart,<br/>deals, group labels, total]
    D --> E{Verifier<br/>cart correct?<br/>allergy safe?<br/>choices complete?}
    E -->|Unclear| F[Ask one<br/>clarification question]
    F --> C
    E -->|Sold out| G[Offer ranked<br/>substitutes]
    G --> C
    E -->|Correct| H[Read back +<br/>wait for confirmation]
    H -->|Customer interrupts<br/>or changes| C
    H -->|Confirmed| I[Save order<br/>pickup code if advance]
    B -->|Complaint or stuck| J[Pause and hand off<br/>transcript + cart to staff]
    J -->|Staff approves / modifies| C
    I --> K[Kitchen queue]
    I --> L[Deduct inventory<br/>by recipe]
    L --> M{Stock check}
    M -->|Low| N[Alert + draft<br/>purchase order]
    N --> O{Admin approves?}
    O -->|Yes| P[Stock received]
    M -->|Finished / expired| Q[Auto sold-out]
    Q --> D
    I --> R[Evaluator report<br/>transcript vs final order]
```

## Example

Customer, by voice: *"Kal 7 baje ke liye Deal 2 book kar do, Pepsi ke sath, kam mirch."*

1. Speech is converted to text and sent to the agent.
2. The agent finds Deal 2, applies the drink substitution and spice level, and checks tomorrow 7 PM against operating hours.
3. The verifier checks the cart. The agent reads back: *"Deal 2, Pepsi, kam mirch, kal 7 baje pickup, total Rs 1,049. Confirm?"*
4. On confirmation, the order is saved with a pickup code and appears on the admin Advance Pickups board.
5. Ingredients are deducted from inventory. If stock runs low, an alert and draft purchase order appear for admin approval.
6. Near pickup time, the kitchen starts preparing, marks the order ready, and marks it picked up when the customer arrives.
7. The evaluator report and customer feedback are saved for quality tracking.

## Technology stack

| Layer | Technology |
|---|---|
| Agent | LangGraph + LangChain, tool calling, checkpointer, interrupts |
| Backend | FastAPI (Python) |
| Database | PostgreSQL |
| Customer and admin web | Next.js (TypeScript, Tailwind CSS), one app |
| Voice | Streaming STT/TTS with voice activity detection for barge-in |
| Evaluation | Scenario benchmark with expected carts and totals |

## Repository structure

```
dastarkhwan-ai/
  backend/                  Agent and API (FastAPI + LangGraph)
  web/                      One Next.js app
    src/app/                Customer web
    src/app/admin/          Admin and kitchen web
    src/features/voice/     Voice module (STT, TTS, barge-in)
    src/lib/api.ts          Customer API client
    src/lib/admin-api.ts    Admin API client
  contracts/fixtures/       Example API responses (the frozen contract)
  data/seed_menu.json       Menu, deals, ingredients, recipes, operating hours
  eval/scenarios.json       Benchmark scenarios with expected results
  docs/team/                Team member guides
  docs/report/              Project report and slides
  mock_server.py            Mock backend for independent development
  test_contracts.sh         API smoke tests
```

## Team

| Member | Responsibility |
|---|---|
| Shahbaz | Team lead, QA, data, evaluation, report |
| Abdullah | AI agent, backend, inventory logic |
| Hafiz Talal | Voice: STT, TTS, barge-in |
| Faizan | Customer web |
| Ali Hamza | Admin web: kitchen, pickups, inventory, analytics |

## API overview

Customer endpoints:

- `GET /menu`
- `POST /chat` — `{session_id, message, channel, interrupted?}`
- `POST /orders/confirm`, `GET /orders/{id}`, `POST /orders/{id}/cancel`
- `POST /reservations`
- `POST /feedback`

Admin endpoints:

- `GET /admin/queue`, `PATCH /admin/orders/{id}`, `PATCH /admin/menu/{id}`
- `GET /admin/reservations`, `GET /admin/advance-pickups`
- `PATCH /admin/handoffs/{id}` — approve, reject, or modify, then resume
- `GET /admin/inventory`, `POST /admin/inventory/{id}/adjust`, `GET /admin/inventory/alerts`
- `POST /admin/purchase-orders`, `PATCH /admin/purchase-orders/{id}`
- `GET /admin/analytics`, `POST /admin/analytics/query`
- `GET /admin/failures`, `GET /admin/daily-summary`

Exact request and response shapes are defined by the JSON fixtures in `contracts/fixtures/`. Frontend and backend are built against these shapes, so every part can be developed and tested independently against the mock server.

## Running the project

Mock backend (no dependencies):

```bash
python3 mock_server.py
# http://localhost:8000
```

Web app:

```bash
cd web
npm install
npm run dev
# http://localhost:3000
```

Backend:

```bash
cd backend
python -m venv venv
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Environment variables are listed in `.env.example`. Real keys stay in local `.env` files and are never committed.

## Testing and evaluation

- `test_contracts.sh` smoke-tests every API endpoint against the mock or real backend.
- `eval/scenarios.json` contains benchmark scenarios covering alias matching, Urdu ambiguity, deal substitution, allergy blocking, group ordering, advance pickup, handoff, inventory alerts, and analytics. Each scenario defines the conversation turns and the expected cart, total, or behaviour.
- Results are reported as exact-order match rate, pass/fail per scenario, clarification rate, response time, and voice recognition accuracy.

## Design rules

- The LLM never invents dishes, prices, availability, or totals.
- Prices, tax, totals, dates, limits, and preparation estimates are computed in code.
- A vague confirmation never places an order.
- Allergy-unsafe items and substitutions are blocked in code.
- Cancel and change are allowed only before preparation starts.
- Phone numbers are validated, read back, and shown masked to staff.
- Analytics answers come from real query results; the LLM never writes raw SQL.
- Purchase orders are drafted by the agent and approved by a human before any ordering.

## Future work

- Mobile application
- Pakistan Sign Language ordering for Deaf customers
- Online payments and SMS notifications
- Phone-call ordering
- Supplier integration for automatic purchase-order delivery

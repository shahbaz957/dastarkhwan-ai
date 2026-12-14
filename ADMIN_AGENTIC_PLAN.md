# Admin Panel — Agentic Upgrade & CRUD Plan

This document lists the **agentic functionality, tools, new pages, and CRUD operations** to add to the Dastarkhwan AI admin panel — while keeping the **exact existing UI design, colors, typography, sidebar, and `admin-*` components unchanged**.

---

## 1. Design Rule: Keep the Existing UI Unchanged

Every new page, drawer, modal, and chat component must reuse the existing design system:
- Layout & containers: `admin-shell`, `admin-card`, `bg-admin-surface`, `bg-admin-surface-muted`, `border-admin-border`
- Accent & buttons: `bg-admin-brand`, `admin-btn-primary`, `admin-btn-secondary`
- Shared components from `web/src/app/admin/_components/AdminUI.tsx`: `PageHeader`, `StatCard`, `StatusBadge`, `LoadingState`, `EmptyState`, `ErrorState`, `getStatusTone`
- No changes to global CSS color tokens, sidebar layout, or typography.

---

## 2. Agentic Functionality to Add

### A. Admin AI Chat Agent ("Manager Copilot")
A chat assistant inside the admin panel (either a new nav item `/admin/agent` or a collapsible drawer inside `web/src/app/admin/layout.tsx`).

- **What it does:** Allows the owner or kitchen manager to ask questions and trigger actions in plain English, Urdu, or Roman Urdu.
- **Why add it:** Staff no longer have to click through 5–6 pages to check status or perform tasks.
- **Example prompts:**
  - *"Which items are low in stock today and draft a purchase order"*
  - *"Mark Chicken Biryani sold out and tell me which deals are affected"*
  - *"Show me all failed AI chats from today and explain what went wrong"*
  - *"Add 10 minutes ETA to all delayed orders"*

### B. Safety & Human-in-the-Loop Confirmation
Before the AI performs any write or high-impact action (price change, order cancellation, purchase order approval, bulk status update):
- Show a confirmation card with the planned action, affected items, and **Approve / Cancel** buttons.
- Display `StatusBadge` pills showing which tool the agent called (e.g., `check_kitchen_load`, `draft_purchase_order`).
- **Why add it:** Keeps automation safe — the agent prepares and recommends actions, and the admin gives final approval.

### C. New Backend Tools for the Admin Agent
Create `backend/app/tools/admin_tools.py` and connect these tools to the LangGraph admin agent:

| Tool | What It Does | Why We Need It |
| :--- | :--- | :--- |
| `get_kitchen_load` | Counts active orders, detects slow/late orders, checks busy status | Warns staff and suggests ETA adjustments during rush hours |
| `bulk_update_orders` | Updates status or ETA for one or multiple orders (with transition validation) | Saves staff from clicking orders one by one |
| `toggle_item_availability` | Marks a dish/deal Available or Sold Out and lists affected combos | Prevents ordering unavailable items |
| `update_menu_item` | Updates price, prep time, modifiers, or proposes new deals | Enables quick natural-language menu updates |
| `forecast_low_stock` | Checks stock vs thresholds plus usage velocity from `InventoryTransactionModel` | Predicts shortages before items run out |
| `draft_purchase_order` | Creates a `draft` PO in `PurchaseOrderModel` with `requires_admin_approval=True` | Removes manual PO drafting |
| `log_stock_adjustment` | Records stock in, stock out, or wastage from chat | Staff can type *"2 kg chicken wasted"* |
| `run_sales_analytics` | Runs real DB queries (top dishes, revenue, peak hours, cancellations, AOV, combos) | Replaces the current keyword `if/elif` matcher in `backend/app/routers/analytics.py` |
| `summarize_agent_failures` | Reads failed `AgentTraceModel` rows and groups root causes | Helps improve the customer-facing AI agent |
| `summarize_handoff` | Condenses a handoff transcript + cart and drafts a staff reply | Saves staff from reading long transcripts |
| `resolve_handoff` | Approves, rejects, or modifies a handoff with a reply | Completes human handoffs directly from chat |
| `search_orders_or_reservations` | Searches orders or bookings by name, pickup code, or status | Fast lookup during busy service |
| `generate_daily_briefing` | Produces a short daily summary of revenue, alerts, ratings, and issues | Gives the owner full context in seconds |

### D. New AI Visibility Pages (Same UI Style)
1. **AI Copilot (`/admin/agent`)** — Chat interface for the admin agent with tool-call pills and confirmation cards.
2. **Agent Traces & Evals (`/admin/traces`)** — Displays `AgentTraceModel` logs (user message, AI reply, `passed`, `failure_category`, evaluation mismatches).
3. **AI Approval Inbox (Dashboard section)** — Single unified list of pending items awaiting admin action (draft POs, waiting handoffs, low-stock alerts).
4. **Daily AI Briefing Card (Dashboard)** — Short generated summary highlighting anomalies, top performers, and urgent actions.

---

## 3. New & Missing CRUD Operations

*(CRUD = Create, Read, Update, Delete)*

| Resource | Currently Exists | Missing / New CRUD to Add | Why |
| :--- | :--- | :--- | :--- |
| **Menu Items** | `GET /menu`, `PATCH /admin/menu/{item_id}` (UI toggles `available` only) | `POST /admin/menu` (create), `DELETE /admin/menu/{item_id}` (delete), plus full Edit UI (name, price, category, prep time, allergens, aliases, tags, modifiers, deal slots) | Owner cannot add new dishes/deals or edit prices from the panel |
| **Recipes** | `RecipeModel` exists in DB only | `GET / POST / PUT / DELETE /admin/recipes/{item_id}` | Needed so inventory deduction and auto sold-out stay accurate |
| **Ingredients** | `GET /admin/inventory`, `POST /admin/inventory/{id}/adjust`, `GET /admin/inventory/alerts` | `POST /admin/inventory` (add), `PATCH /admin/inventory/{id}` (edit threshold, supplier, expiry, unit), `DELETE /admin/inventory/{id}` | Staff cannot add new ingredients or update supplier/expiry data |
| **Purchase Orders** | `POST /admin/purchase-orders`, `PATCH /admin/purchase-orders/{id}` | `GET /admin/purchase-orders` (list), `GET /admin/purchase-orders/{id}`, `PATCH` line items before approval, `DELETE` drafts | **Bug fix:** `web/src/app/admin/purchase-orders/page.tsx` currently calls `POST /admin/purchase-orders` on every page load |
| **Handoffs** | `PATCH /admin/handoffs/{id}` only | `GET /admin/handoffs` (list), plus custom `reply_text` field in UI | `web/src/lib/admin-api.ts` already calls `GET /admin/handoffs`, which is missing in `backend/app/routers/handoffs.py` |
| **Reservations** | `POST /reservations`, `GET /admin/reservations` | `PATCH /admin/reservations/{id}` (confirm, seated, completed, cancelled, no-show, reschedule), `DELETE /admin/reservations/{id}` | Reservations page is currently read-only |
| **Feedback** | `POST /feedback` only | `GET /admin/feedback` (list + filter by rating/tags), `PATCH /admin/feedback/{id}` (mark reviewed/resolved) | Average score alone does not show which orders had problems |
| **Orders** | `GET /admin/queue` (active only), `PATCH /admin/orders/{id}` | `GET /admin/orders` (searchable history including completed & cancelled) | Managers need past orders for support, refunds, and audits |
| **Agent Traces** | Counts only in `GET /admin/failures` | `GET /admin/traces` (paginated, filterable by `passed`, `failure_category`, `session_id`) | Allows inspecting and debugging actual failed AI conversations |

---

## 4. Advanced Agentic Features (Phase 2 / Next-Level)

Features that reuse your existing stack (LangGraph, FastAPI, WebSockets, Voice endpoints, and DB models) to make the admin panel stand out without changing UI colors or layout:

| Feature | What It Does | Existing Project Pieces Reused |
| :--- | :--- | :--- |
| **Multi-Agent Team (Supervisor + Specialists)** | Routes admin requests to specialist agents: **Kitchen Ops**, **Inventory & Purchasing**, **Menu & Pricing**, and **Analytics & QA** | LangGraph orchestration in `backend/app/agent/` |
| **Proactive Autonomous Triggers** | Background checks that push ready-to-approve cards: **Rush-Hour Guard** (bump ETA), **Expiry Rescue** (suggest discount deal using expiring stock), **Auto-Restock Proposal**, and **Quality Drop Alert** | `RecipeModel`, `InventoryAlertModel`, `PurchaseOrderModel`, `FeedbackModel` |
| **Self-Healing Customer Agent** | Analyzes failed chats (`wrong_item`, `repeated_clarification`, `unresolved`) and suggests missing English/Urdu/Roman Urdu aliases with 1-click approve | `AgentTraceModel`, `MenuItemModel.aliases`, `FeedbackModel` |
| **Voice-Powered Manager Copilot** | Hands-free kitchen voice commands in English/Urdu (e.g., *"Biryani sold out mark kar do"*, *"Order 104 ready hai"*, *"2 kg tamatar waste ho gaye"*) | Existing `/transcribe` and `/speak` in `backend/app/routers/voice.py` |
| **What-If Demand & Profit Simulator** | Simulates price changes, combo bundles, and whether current stock can handle upcoming orders (e.g., *"Do we have enough stock for 40 Friday dinner orders?"*) | `RecipeModel`, `IngredientModel`, `InventoryTransactionModel` |
| **Live Streaming Agent Steps** | Streams agent progress live in the chat (`Planning -> Calling tool -> Drafting PO -> Ready for approval`) instead of a static spinner | Existing WebSocket pattern in `backend/app/routers/chat_ws.py` |
| **Role-Based Guardrails + Audit Log & Undo** | Kitchen staff can manage orders/availability; owner/manager can edit prices, approve POs, delete items. Logs every AI action (`before`, `after`, `tool`, `approved_by`) with **1-click Undo** | `OrderModel.status_history` pattern + new `admin_audit_logs` table |

### 4.1 AI Revenue Booster & Combo Deal Generator (End-to-End Scenario)

When the admin asks *"Revenue is not good today — create deals to increase our revenue"*, the agent must combine **sales analytics**, **recipe-level inventory verification**, and **human-in-the-loop approval** before publishing any deal.

#### Required Tools
1. `diagnose_revenue()` — identifies why revenue is low (fewer orders, low AOV, cancellations, slow hours).
2. `find_combo_opportunities()` — finds top-selling dishes, slow-moving items, `popular_combos`, and excess/expiring stock.
3. `check_deal_stock_readiness(items)` — maps each proposed dish through `RecipeModel` → `IngredientModel` to verify stock levels, `low_threshold`, and `expiry_date`.
4. `propose_combo_deal(items, target_discount)` — calculates normal price, bundle price, discount %, and projected AOV lift.
5. `publish_deal(deal_payload)` — creates `MenuItemModel(type="deal", slots=...)` **only after** stock passes and admin approves.
6. `track_deal_performance(deal_id)` — tracks sales and revenue lift after publishing to recommend keeping, adjusting, or retiring the deal.

#### Professional Scenario: Low-Stock Detected While Creating a Deal

```mermaid
flowchart TD
    A["Admin: 'Revenue is down, make combo deals to boost sales'"] --> B["Agent calls diagnose_revenue() & find_combo_opportunities()"]
    B --> C["Agent drafts 'Biryani Feast Combo' (Biryani + Seekh Kabab + 2 Cold Drinks)"]
    C --> D["Agent calls check_deal_stock_readiness() via RecipeModel"]
    D --> E{"All ingredients sufficiently stocked & not expired?"}
    E -- "No (e.g., Cold Drinks / Chicken low)" --> F["Pause Publishing — Show Warning Card"]
    F --> G{"Admin Decision"}
    G -- "Add Stock / Approve Draft PO" --> H["Admin updates stock via Inventory Adjust or approves PO"]
    H --> D
    G -- "Swap Item" --> I["Agent replaces low-stock item with high-stock alternative"]
    I --> D
    E -- "Yes" --> J["Show Final Deal Approval Card (Price, Discount %, Expected AOV Lift)"]
    J --> K["Admin clicks 'Approve & Publish Deal'"]
    K --> L["Agent calls publish_deal() -> Live on Customer Menu & Chat Agent"]
    L --> M["Agent logs audit record & tracks performance via track_deal_performance()"]
```

#### Step-by-Step Flow
1. **Diagnosis:** The admin asks how to improve today's low revenue. The agent analyzes `OrderModel` and finds revenue is down, AOV is Rs. 950, Chicken Biryani sells strongly, and drinks/sides are rarely added.
2. **Drafting the Deal:** The agent proposes **Biryani Feast Combo — Rs. 1,199** *(normal Rs. 1,380, save 13%; projected AOV lift from Rs. 950 → Rs. 1,199)*.
3. **Automatic Stock Verification:** Before showing a Publish button, the agent checks every ingredient through `RecipeModel` and `IngredientModel`. Suppose **Cold Drinks** is below `low_threshold` (only 4 cans left) or **Chicken** is low.
4. **Blocking & Asking Admin (Safety Gate):** The agent **refuses to publish** and shows a clear warning card:
   - *⚠️ Cannot publish "Biryani Feast Combo" yet: `cold_drinks` is low (4 units left, recommended minimum 20).*
   - Gives the admin **3 one-click options**:
     - **`Add Stock Now`** — opens quick stock-in form (calls `POST /admin/inventory/{id}/adjust`).
     - **`Draft Purchase Order`** — creates a draft PO for the missing ingredient (`PurchaseOrderModel`).
     - **`Swap Item`** — replaces the low-stock item with an available high-stock alternative (e.g., Raita or Mint Margarita).
5. **Re-Verification After Restock:** As soon as the admin adds stock (or marks the PO received), the agent automatically re-runs `check_deal_stock_readiness()`.
6. **Final Approval & Publish:** Once all ingredients pass, the warning clears and the **Approve & Publish Deal** button activates. When approved, the agent saves the deal via `publish_deal()` so it immediately appears on both the **Customer Menu** and the **Customer Ordering Agent**.
7. **Audit & Performance Tracking:** Every step is recorded in the audit log, and the agent later reports whether the deal actually boosted revenue via `track_deal_performance()`.

#### Guardrails (Professional Standards)
- Never publish a deal containing a **sold-out, low-stock, or expired** ingredient without admin resolution.
- Always show **normal price vs. deal price**, **discount %**, **stock status**, and **data-backed reason**.
- Always require explicit **admin approval** before publishing or modifying live menu prices.
- Reuse existing `StatusBadge` tones (`warn` for low stock, `danger` for expired/out of stock, `success` for ready to publish) so the UI stays 100% consistent.

---

## 5. Recommended Implementation Order

1. **Fix missing `GET` endpoints:** `handoffs`, `purchase-orders` (and stop `purchase-orders/page.tsx` from calling `POST` on load), `feedback`, `traces`, and `orders` history.
2. **Add core CRUD APIs & UI modals:** Menu Items, Recipes, Ingredients, Reservations, Feedback review status.
3. **Build Admin AI Tools:** Create `backend/app/tools/admin_tools.py` and replace keyword matching in `analytics.py` with real tool calls.
4. **Add Admin AI Copilot & Visibility UI:** `/admin/agent` (or drawer), `/admin/traces`, Dashboard Daily Briefing, and Approval Inbox — strictly reusing existing `admin-*` styles and `AdminUI.tsx` components.
5. **Add Advanced Features (High Impact First):**
   1. Live tool-call streaming + Human-in-the-loop Approve / Undo audit log
   2. Self-healing alias/failure fixer using `AgentTraceModel`
   3. Voice commands for Kitchen Ops using `/transcribe` & `/speak`
   4. Multi-agent Supervisor, Proactive Triggers, and What-If Simulator

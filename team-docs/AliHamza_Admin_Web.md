# Ali Hamza — Admin Web (Kitchen + Staff)

Everything the restaurant staff sees is your work. An order comes in, the kitchen accepts it, it becomes ready — all of that happens on your screens. The customer side is Faizan's, the backend is Abdullah's. You take data from the API, show it correctly, and update order status.

## Your responsibility
- Build the kitchen queue (list of incoming orders)
- Change order status: accepted → preparing → ready → completed
- Turn menu items available / sold out (toggle)
- Show the reservations list
- Handoff inbox: when the agent gets stuck, show staff the transcript + cart
- Show evaluation result and simple analytics

## Goal (by end of Day 2 — deadline is 2 days)
- Customer places an order, it appears in your queue immediately
- Staff changes status, and the customer sees the updated status
- If you mark an item sold out, the customer cannot order it
- A handoff case reaches staff with the full conversation, so the customer does not repeat everything

## Your place in the repo
- Only `web/src/app/admin/` and `web/src/lib/admin-api.ts` are yours
- Do not touch Faizan's `web/src/lib/api.ts`. You have your own admin-api file, so there will be no merge conflicts
- Customer screens are Faizan's, voice is Hafiz Talal's. Do not touch those
- Branch: `feat/hamza-admin`
- Send your work as a PR. Shahbaz will review and merge

## Screens you must build (5)
- Kitchen queue — each order: items, quantity, spice, deal selections, total, time, channel (voice/text)
- Order detail / status buttons — accepted, preparing, ready, completed
- Menu availability — on/off toggle next to every item
- Reservations list — name, masked phone, date/time read-back, party size
- Handoff + analytics — handoff cases (transcript, cart, reason), evaluation pass/fail, and 4 simple numbers: most ordered dish, busy hours, cancelled orders, deal performance


## Complete pages you must cover (no page missing)
Build these routes in `web/src/app/admin/`. A page is done only when its scenario passes on mock data AND on the real API.
- `/admin` Dashboard home — today's orders, revenue, pending orders, advance pickups due soon, low-stock alerts, handoff waiting count, daily summary card. Scenario: admin opens one page and knows the whole restaurant state
- `/admin/kitchen` Kitchen queue — pending orders first, items/qty/spice/deal selections/grouped by person, channel, time waiting, ETA, evaluation fail highlighted. Status buttons: Accept → Preparing → Ready → Completed. Scenario: new order appears within 3 seconds, status change reaches customer
- `/admin/orders/[id]` Order detail — full items, customer name, masked phone, total, evaluation report (passed/mismatches), status history. Scenario: failed evaluation order is clearly flagged before kitchen cooks it
- `/admin/pickups` Advance pickups board — sorted by pickup time, time left, pickup code, start-preparing time, status buttons Preparing → Ready for Pickup → Picked Up, plus Cancel/No-Show, overdue red, completed list. Scenario: tomorrow 7 PM pickup tracked until picked up, nothing disappears
- `/admin/menu` Menu availability — every item with available/sold-out toggle, auto sold-out reason shown when ingredient finished. Scenario: toggle off → customer menu greys item; ingredient finished → item blocked with reason
- `/admin/reservations` Reservations — name, masked phone, exact date/time, party size, status. Scenario: "kal 8 baje, 4 log" booking shows correct date/time
- `/admin/handoffs` Handoff inbox — summary, full transcript, cart, reason, Approve / Reject / Modify buttons. Scenario: staff approves, customer conversation resumes, customer does not repeat order
- `/admin/inventory` Inventory — ingredient, stock, unit, threshold, expiry, supplier, low=yellow, finished/expired=red, stock in/out/wastage form. Scenario: order deducts stock, low stock alert appears
- `/admin/purchase-orders` Purchase orders — agent-drafted orders with suggested quantity and reason, Approve/Reject, Mark Received when delivery arrives. Scenario: approve → mark received → stock increases → blocked dish available again
- `/admin/analytics` Analytics — charts for most ordered dish, peak hours, cancellations, deal performance, average order value, plus question box for owner queries. Scenario: "Which dish sold most this week?" shows answer with numbers
- `/admin/feedback` Feedback + failures — ratings list, failure counts by category (wrong item, wrong qty, repeated clarification, API failure, disconnect, unresolved). Scenario: repeated clarification problem is visible to owner
- Every page: loading state, empty state, error state with retry, large readable fonts for kitchen use

## Complete flow you are part of
1. Customer confirms order → it appears in your kitchen queue (polling every 3 seconds)
2. You accept and move status forward → customer sees each change live
3. Advance pickup stays on pickups board → kitchen starts near start-preparing time → ready → picked up/completed
4. Ingredient runs low → alert on dashboard → agent draft purchase order → you approve → delivery received → stock back up
5. Agent gets stuck → handoff inbox → you approve/reject/modify → conversation resumes
6. Day ends → daily summary and analytics show owner the full picture

## Your scenario checklist (test each one yourself)
- [ ] New order appears in queue, deal shown expanded, group order grouped by person
- [ ] Status buttons move forward only, customer sees change
- [ ] Advance pickup tracked: scheduled → preparing → ready → picked up, overdue highlighted
- [ ] Availability toggle works, auto sold-out reason shown
- [ ] Reservation list correct, phone masked
- [ ] Handoff approve/reject/modify works and resumes
- [ ] Evaluation failed order highlighted with mismatches
- [ ] Low-stock and expiry alerts visible, purchase order approve + mark received raises stock
- [ ] Analytics charts + owner question answer
- [ ] Feedback and failure counts visible
- [ ] Loading, empty, error states on every page

## How to use the API
- All admin calls go through your own file: `web/src/lib/admin-api.ts`
- Keep a switch in it: `NEXT_PUBLIC_USE_MOCKS=true/false`
- Mock on: show data from `contracts/fixtures/` (admin_queue, admin_reservations, admin_analytics)
- Mock off: call the real API at `NEXT_PUBLIC_API_URL`
- Integration means only turning that switch off
- Endpoints: `GET /admin/queue`, `PATCH /admin/orders/{id}`, `PATCH /admin/menu/{id}`, `GET /admin/reservations`, `GET /admin/analytics`
- Refresh the queue every 3 seconds (polling). Do not add WebSockets
- Always show the masked phone number the API gives. Never show a full number on screen

## Rules you must follow
- Status only moves forward, never backward (after ready, it cannot go back to preparing)
- Show deal orders expanded for the kitchen, for example "Deal 2: Biryani + Pepsi, kam mirch". The API gives `kitchen_summary`, show that
- Highlight evaluation-failed orders in a different color so staff checks them first
- Loading state and empty-queue state are required. Never show a blank screen
- In analytics, show only the 4 numbers the API gives. Do not calculate your own

## Design choice is yours
- UI library and colors are your choice. Keep fonts large and clear, kitchen staff read from a distance
- Do not spend time on heavy animation. First make everything work

## Independence
- Your work does not depend on anyone. Start immediately against the admin fixtures in `contracts/fixtures/` and `mock_server.py` in the repo root. If Abdullah's backend or Faizan's customer web is not ready, your admin screens still build and test fully on mock data.
- Deadline is **2 days**. If you are blocked more than 30 minutes, build against the mock/fixture and tell Shahbaz. Never wait.

## Day-by-day
- **Day 1:** All admin screens working on mock data first, then evening: turn mock off, connect Abdullah's real API, test queue with a real order
- **Day 2 morning:** Advance pickups board, inventory/alerts, purchase-order approval, handoff actions, analytics verified
- **Day 2 afternoon:** Polish and bug fixes only. Demo rehearsal with the team

## How to test alone (wait for nobody)
- First test all screens in mock mode
- Then run `python3 mock_server.py` and point the API URL at it
- An order should appear in the queue, and status buttons should change its status
- Even if Abdullah's backend is not ready, your work can be fully tested
- You have no direct link with Faizan — orders reach your queue through the database

## Integration
- Day 1 evening: switch from mock to Abdullah's real API
- Day 2 morning: full loop test — Faizan orders, your queue shows it, you change status, Faizan sees it
- Day 2 afternoon: feature freeze, fixes and rehearsal only

## Done checklist
- [ ] Orders appear in the queue, deals shown expanded
- [ ] Status buttons work and the customer sees the change
- [ ] Availability toggle works
- [ ] Handoff case shows transcript + cart
- [ ] The 4 analytics numbers are visible


## Additional modules (all 12 are in scope — your part)
- **Module 5 Group ordering:** kitchen view groups items by `person_label` so staff can pack per person
- **Module 6 Scheduled ordering:** separate "Scheduled" section in queue, sorted by `scheduled_for`, with exact date/time. Move to live queue when time comes (button is fine)
- **Module 7 Kitchen dashboard (your main module):** live queue, pending vs completed sections, status buttons, polling every 3 seconds
- **Module 8 Workload:** show pending order count + estimated load on dashboard so staff sees how busy the kitchen is
- **Module 9 Staff handoff:** handoff inbox with summary + transcript + cart + reason, plus Approve / Reject / Modify buttons (`PATCH /admin/handoffs/{id}`). Customer conversation resumes after staff action
- **Module 10 Evaluator:** show evaluation report per order (passed/failed, mismatches). Failed orders highlighted at top
- **Module 11 Feedback + failure analysis:** feedback list (rating + category) and failure counts by category from `GET /admin/failures` (wrong item, wrong qty, repeated clarification, API failure, disconnect, unresolved)
- **Module 12 Owner analytics:** analytics page with charts (most ordered, peak hours, cancellations, deal performance, average order value) PLUS a question box: owner types "Which dish sold most this week?" → `POST /admin/analytics/query` → show answer + numbers. You only render, Abdullah's backend answers


## Advance pickup tracking (kitchen/admin)
- Separate "Advance Pickups" board in admin, sorted by pickup time (soonest first)
- Each pickup shows: pickup time, time left, customer name, masked phone, items, total, pickup code, status
- Status buttons: Start Preparing → Ready for Pickup → Picked Up (completed). Also Cancel and No-Show
- Highlight: due within 30 minutes (yellow), overdue / ready but not picked up (red), completed today (separate completed list)
- Kitchen starts preparing near `start_preparing_at` from API, so food is fresh at pickup time, not cooked hours early
- Nothing disappears: every advance pickup stays tracked until picked_up, cancelled, or no_show


## Inventory + operations dashboard
- **Inventory page:** every ingredient with current stock, unit, threshold, expiry, supplier. Low stock = yellow, finished/expired = red
- **Alerts panel on dashboard home:** "Chicken patties low — 8 left", "Milk expires tomorrow", "3 advance pickups due in 30 min", "Kitchen busy: 12 pending orders"
- **Reorder approval:** agent drafts purchase order with suggested quantity and reason. You show Approve / Reject buttons. On approve, stock-in is recorded when delivery arrives (button: Mark Received)
- **Stock adjustment:** simple form for stock in (new delivery), stock out, and wastage entry with reason
- **Auto sold-out visibility:** dishes blocked by finished ingredients show as "Unavailable — ingredient finished", different from manual toggle
- **Daily summary card:** orders, revenue, top dish, cancellations, wastage, low-stock list, feedback average

---

# Tension ni leni bhai i Know deadline bht short ha and also i know ye mainly meri waja se hua to mazrat, but we can do it with unity InshAllah. Thanks for understanding , i will be very thankful to you, Sweet Ali Hamza

# Ali Hamza — Admin Web (Kitchen + Staff)

Everything the restaurant staff sees is your work. An order comes in, the kitchen accepts it, it becomes ready — all of that happens on your screens. The customer side is Faizan's, the backend is Abdullah's. You take data from the API, show it correctly, and update order status.

## Your responsibility
- Build the kitchen queue (list of incoming orders)
- Change order status: accepted → preparing → ready → completed
- Turn menu items available / sold out (toggle)
- Show the reservations list
- Handoff inbox: when the agent gets stuck, show staff the transcript + cart
- Show evaluation result and simple analytics

## Goal (by end of Day 3)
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

## Day-by-day
- **Day 1:** All admin screens working on mock data
- **Day 2:** Turn mock off, connect Abdullah's real API. Test the queue with an order from Faizan's side
- **Day 3:** Polish and bug fixes only. Rehearse the demo flow

## How to test alone (wait for nobody)
- First test all screens in mock mode
- Then run `python3 mock_server.py` and point the API URL at it
- An order should appear in the queue, and status buttons should change its status
- Even if Abdullah's backend is not ready, your work can be fully tested
- You have no direct link with Faizan — orders reach your queue through the database

## Integration
- Day 1 evening: switch from mock to Abdullah's real API
- Day 2: Faizan places an order, it appears in your queue, you change status, Faizan sees it — test this full loop
- Day 3: no new features, fixes only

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

# Faizan — Customer Web (Next.js)

Everything the customer sees is your work: menu, deals, chat, cart, and order status. The backend is Abdullah's, voice is Hafiz Talal's. You take data from the API and show it correctly.

## Your responsibility
- Build all customer screens
- Show menu and deals, let the customer customize a deal
- Chat UI where the customer types or speaks
- Show cart, confirmation, and order status
- Reservation form

## Goal (by end of Day 3)
- Customer sees the menu, picks a deal, orders through chat
- Cart and total are always correct on screen
- After confirmation, status changes are visible (placed → preparing → ready)
- If the page refreshes, the cart comes back

## Your place in the repo
- The `web/` folder is yours, except `web/src/features/voice/` (Hafiz Talal) and `web/src/app/admin/` (Ali Hamza). Do not touch those
- Branch: `feat/faizan-customer-web`
- Send your work as a PR. Shahbaz will review and merge

## Screens you must build (6)
- Home / Menu — items, price, available or sold out, clearly shown
- Deal card + customize sheet — deal slots come from the API (main, drink, side); each slot is radio choices
- Chat — type to order, agent replies, and a place for the voice button (Talal's module goes here)
- Cart drawer — items, quantity, spice, deal selections, total
- Order status — poll every 3 seconds for status changes
- Reservation form — name, phone, date, time, party size

## How to use the API
- All your calls go through one file: `web/src/lib/api.ts`
- Keep a switch in it: `NEXT_PUBLIC_USE_MOCKS=true/false`
- Mock on: show data from `contracts/fixtures/`
- Mock off: call the real API at `NEXT_PUBLIC_API_URL`
- Integration means only turning that switch off. Nothing else should change
- Endpoints: `GET /menu`, `POST /chat`, `POST /orders/confirm`, `GET /orders/{id}`, `POST /orders/{id}/cancel`, `POST /reservations`
- Response shapes are in the fixtures. Use exactly those fields, do not invent your own
- You are the single owner of the `POST /chat` call — for typed text and for Talal's voice transcripts. Talal gives you `onTranscript(text, {interrupted})`; you send `{session_id, message: text, channel: "voice", interrupted}` and give him `reply_text` back to speak. One sender only, otherwise duplicate orders will happen
- Admin calls are not in your file. Ali Hamza has his own `web/src/lib/admin-api.ts`

## UI rules you must follow
- Price and total always come from the API. Never calculate them yourself
- Show the cancel button only when `can_cancel` is true
- When `needs_confirmation` is true, show a clear confirm button
- Sold out items cannot be ordered; grey them out
- Save `session_id` in the browser and reuse it after refresh
- If `recovered_session` is true, show a banner: "Welcome back, continue your previous order?"
- Every screen needs loading and error states. Never show a blank screen

## Design choice is yours
- UI library, colors, and layout are your choice. Keep it clean and simple
- It must look fine on mobile too, the demo may happen on a phone
- Do not spend time on heavy animation. First make everything work, then make it pretty

## Day-by-day
- **Day 1:** All screens working on mock data. Put a fake voice button
- **Day 2:** Turn mock off, connect Abdullah's real API. Plug in Talal's voice module. Check status polling
- **Day 3:** Polish and bug fixes only. Run the demo flow twice

## How to test alone (wait for nobody)
- First test all screens in mock mode
- Then run `python3 mock_server.py` and point the API URL at it
- Type "karahi chahiye" in chat — you should get the clarification reply
- Type "Deal 2" — you should get the deal cart
- Even if Abdullah's backend is not ready, your work can be fully tested

## Integration
- Day 1 evening: switch from mock to Abdullah's real API
- Day 2: plug in Talal's voice module, run the full demo together
- Day 3: no new features, fixes only

## Done checklist
- [ ] Menu + deal customize works
- [ ] Chat order, cart, and total are correct
- [ ] After confirmation, status changes are visible
- [ ] Cart survives a page refresh
- [ ] Voice button place is ready and Talal's module is plugged in


## Additional modules (all 12 are in scope — your part)
- **Module 2 Session recovery:** keep `session_id` in browser storage. On load, if backend returns `recovered_session: true`, show banner: "Welcome back! Continue your previous order?" with saved cart
- **Module 5 Group ordering:** cart grouped by `person_label` (Person 1, Person 2...). Customer can add person, assign items per person, edit one person's item without touching others. One combined total from API
- **Module 6 Scheduled ordering:** date/time picker option "Order for later" + voice/text scheduled orders shown with exact date/time read-back. Scheduled orders list with status. Reminder banner when scheduled time is near
- **Module 7 Kitchen status:** customer sees live status (confirmed → preparing → ready) by 3-second polling, ready state highlighted
- **Module 8 Workload ETA:** show `eta_minutes` from API before confirmation and on status screen. If kitchen is busy, show the delay clearly
- **Module 11 Feedback:** after order completes, show rating (1–5) + category (wrong item, late, quality, other) form, submit `POST /feedback`. Also accept Talal's voice rating and submit it the same way
- Modules 3/4/9/10/12 need no new screens: substitution options, configuration questions, and handoff message appear in chat/cart from API fields. Just render them


## Advance pickup orders
- Customer can choose "Pickup later" and pick date/time, or say it in chat/voice ("kal 7 baje pickup")
- After confirmation show: exact pickup date/time, pickup code, order summary, total
- My Orders section lists advance pickups with live status: scheduled → preparing → ready for pickup → picked up
- Show reminder banner when pickup time is near, and "Ready for pickup" clearly when kitchen marks it ready
- Cancel/change button only while backend says `can_cancel` / `can_change`


## Inventory effect on customer side
- No inventory screens for you. Only effect: if an ingredient finishes, backend marks dishes unavailable and your menu greys them out automatically (same sold-out handling). Agent offers substitutes in chat

---

# Tension ni leni bhai i Know deadline bht short ha and also i know ye mainly meri waja se hua to mazrat, but we can do it with unity InshAllah. Thanks for understanding , i will be very thankful to you, Sweet Faizan

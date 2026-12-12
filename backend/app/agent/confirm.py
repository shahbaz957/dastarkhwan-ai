from app.agent.state import DastarkhwanAgentState

def confirm_node(state: DastarkhwanAgentState) -> dict:
    """
    Handles confirmation readback and checks if the customer gave a clear affirmative response.
    A vague 'ji' or neutral response does NOT confirm the order.
    """
    user_message = state.get("reply_text", "").strip().lower()
    cart = state.get("cart", {"items": [], "subtotal": 0, "tax": 0, "total": 0})
    eta = state.get("eta_minutes") or 25
    customer = state.get("customer") or {}
    readback_notes = []
    if state.get("allergies"):
        readback_notes.append("Allergy noted: " + ", ".join(state["allergies"]) + ".")
    if customer.get("phone"):
        readback_notes.append(f"I have your phone as {customer['phone']}.")
    notes = (" " + " ".join(readback_notes)) if readback_notes else ""

    # Check for clear yes vs vague 'ji'
    positive_keywords = ["haan", "yes", "confirm", "theek hai", "sahi hai", "kar dein", "okay", "ok", "bilkul"]

    is_clear_yes = False
    for kw in positive_keywords:
        if kw in user_message:
            is_clear_yes = True
            break

    # If the message is just 'ji' or 'jee' without other affirmative confirmation, treat as ambiguous/needs clarification
    if user_message in ("ji", "jee", "hmmm", "achha"):
        is_clear_yes = False

    if is_clear_yes:
        # Proceed to order creation/saving
        pickup = ""
        if state.get("scheduled_for"):
            from datetime import datetime
            when = datetime.fromisoformat(state["scheduled_for"])
            pickup = f" Pickup {when.strftime('%A, %B %d at %I:%M %p')}, code {state.get('pickup_code', 'pending')}."
        return {
            "needs_confirmation": False,
            "order_status": "placed",
            "reply_text": f"Aapka order confirm ho gaya hai! Total Rs {cart.get('total', 0):,} hai, lagbhag {eta} minutes mein tayyar ho jaye ga.{pickup}{notes}"
        }
    else:
        # Keep confirmation pending and read back details
        items_str = ", ".join([f"{i['qty']} {i['name']}" for i in cart.get("items", [])])
        total = cart.get("total", 0)
        pickup = ""
        if state.get("scheduled_for"):
            from datetime import datetime
            when = datetime.fromisoformat(state["scheduled_for"])
            pickup = f" Pickup {when.strftime('%A, %B %d at %I:%M %p')}, code {state.get('pickup_code', 'pending')}."
        reply_text = f"Readback: {items_str}. Total is Rs {total:,} including tax, about {eta} minutes.{pickup}{notes} Shall I confirm this order?"
        return {
            "needs_confirmation": True,
            "reply_text": reply_text
        }

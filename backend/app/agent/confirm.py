import re
from app.agent.nlu import is_vague_confirmation
from app.agent.state import DastarkhwanAgentState


def _prefers_urdu(state: DastarkhwanAgentState) -> bool:
    return state.get("channel") == "voice" or bool(
        re.search(r"[\u0600-\u06FF]", state.get("reply_text", ""))
    )


def confirm_node(state: DastarkhwanAgentState) -> dict:
    """
    Handles confirmation readback and checks if the customer gave a clear affirmative response.
    A vague 'ji' or neutral response does NOT confirm the order.
    """
    user_message = state.get("reply_text", "").strip().lower()
    cart = state.get("cart", {"items": [], "subtotal": 0, "tax": 0, "total": 0})
    eta = state.get("eta_minutes") or 25
    customer = state.get("customer") or {}
    urdu_mode = _prefers_urdu(state)
    readback_notes = []
    if state.get("allergies"):
        readback_notes.append("Allergy noted: " + ", ".join(state["allergies"]) + ".")
    if customer.get("phone"):
        readback_notes.append(f"I have your phone as {customer['phone']}.")
    notes = (" " + " ".join(readback_notes)) if readback_notes else ""

    positive_keywords = [
        "haan", "yes", "confirm", "theek hai", "sahi hai", "kar dein", "okay", "ok", "bilkul",
        "ہاں", "جی ہاں", "ٹھیک ہے", "صحیح ہے", "بالکل", "کنفرم", "کر دیں", "کر دو", "اوکے",
    ]

    llm_intent = (state.get("llm_plan") or {}).get("intent")
    is_clear_yes = llm_intent == "confirm_order" or any(kw in user_message for kw in positive_keywords)

    # Hard guardrail: vague responses never place an order
    if is_vague_confirmation(user_message) or llm_intent == "reject_confirm":
        is_clear_yes = False

    if is_clear_yes:
        pickup = ""
        if state.get("scheduled_for"):
            from datetime import datetime
            when = datetime.fromisoformat(state["scheduled_for"])
            pickup = (
                f" پک اپ {when.strftime('%A, %B %d at %I:%M %p')}، کوڈ {state.get('pickup_code', 'pending')}۔"
                if urdu_mode
                else f" Pickup {when.strftime('%A, %B %d at %I:%M %p')}, code {state.get('pickup_code', 'pending')}."
            )
        reply = (
            f"آپ کا آرڈر کنفرم ہو گیا ہے! کل بل {cart.get('total', 0):,} روپے ہے، تقریباً {eta} منٹ میں تیار ہو جائے گا۔{pickup}{notes}"
            if urdu_mode
            else f"Aapka order confirm ho gaya hai! Total Rs {cart.get('total', 0):,} hai, lagbhag {eta} minutes mein tayyar ho jaye ga.{pickup}{notes}"
        )
        return {
            "needs_confirmation": False,
            "order_status": "placed",
            "reply_text": reply,
        }
    else:
        items_str = ", ".join([f"{i['qty']} {i['name']}" for i in cart.get("items", [])])
        total = cart.get("total", 0)
        pickup = ""
        if state.get("scheduled_for"):
            from datetime import datetime
            when = datetime.fromisoformat(state["scheduled_for"])
            pickup = (
                f" پک اپ {when.strftime('%A, %B %d at %I:%M %p')}، کوڈ {state.get('pickup_code', 'pending')}۔"
                if urdu_mode
                else f" Pickup {when.strftime('%A, %B %d at %I:%M %p')}, code {state.get('pickup_code', 'pending')}."
            )
        reply_text = (
            f"آرڈر کا خلاصہ: {items_str}۔ ٹیکس سمیت کل بل {total:,} روپے ہے، تقریباً {eta} منٹ لگیں گے۔{pickup}{notes} کیا میں آرڈر کنفرم کر دوں؟"
            if urdu_mode
            else f"Readback: {items_str}. Total is Rs {total:,} including tax, about {eta} minutes.{pickup}{notes} Shall I confirm this order?"
        )
        return {
            "needs_confirmation": True,
            "reply_text": reply_text,
        }

from app.agent.lang_prefs import wants_urdu_reply
import re
import unicodedata
from app.agent.state import DastarkhwanAgentState

def confirmation_text(message: str) -> str:
    # Normalize Urdu diacritics and punctuation without removing negation.
    text = unicodedata.normalize("NFKC", message).lower()
    text = "".join(ch for ch in text if not unicodedata.category(ch).startswith("M"))
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


# Canonicalize only known confirmation vocabulary. Unknown words (including
# negation, reservation terms and menu items) remain in the phrase.
_CONFIRM_WORDS = {
    "ہاں": "haan", "جی": "ji", "یس": "yes", "کنفرم": "confirm",
    "آرڈر": "order", "ارڈر": "order", "کر": "kar", "دو": "do",
    "دیں": "dein", "دے": "de", "کرو": "karo", "کریں": "karein",
    "ٹھیک": "theek", "ہے": "hai", "پلیز": "please",
    "بالکل": "bilkul", "صحیح": "sahi", "اوکے": "okay", "پکا": "confirm",
}

_CONFIRM_PHRASES = {
    "yes please confirm", "yes please confirm the order", "yes please", "place my order",
    "yes", "yes confirm", "yes confirm order", "yes confirm the order",
    "confirm", "confirm order", "confirm my order", "confirm the order",
    "confirm the order please", "please confirm", "please confirm my order", "okay", "ok", "haan",
    "haan confirm", "haan confirm kar do", "haan kar dein", "confirm kar do",
    "order confirm kar do", "order confirm kar dein", "theek hai", "sahi hai",
    "bilkul", "kar dein", "order confirm karo", "yes confirm kar do",
    "yes confirm kar dein", "haan confirm kar dein", "confirm kar dein",
    "ji confirm kar dein", "ji haan", "ji confirm kar do", "ji confirm",
    "haan order confirm kar do", "haan order confirm kar dein",
    "yes order confirm kar do", "yes order confirm kar dein",
    "confirm karo", "confirm karein", "order confirm karein",
    "haan confirm karo", "ji order confirm kar do", "ji order confirm kar dein",
    "yes confirm karo", "please order confirm kar do", "please confirm kar do",
}


def is_explicit_confirmation(message: str) -> bool:
    if "?" in message or "؟" in message:
        return False
    text = confirmation_text(message)
    canonical = " ".join(_CONFIRM_WORDS.get(word, word) for word in text.split())
    # Exact phrase matching prevents 'do not confirm' and other mixed requests
    # from accidentally placing an order.
    return canonical in _CONFIRM_PHRASES


def confirm_node(state: DastarkhwanAgentState) -> dict:
    """
    Handles confirmation readback and checks if the customer gave a clear affirmative response.
    A vague 'ji' or neutral response does NOT confirm the order.
    """
    user_message = state.get("reply_text", "").strip().lower()
    cart = state.get("cart", {"items": [], "subtotal": 0, "tax": 0, "total": 0})
    eta = state.get("eta_minutes") or 25
    customer = state.get("customer") or {}
    urdu_mode = wants_urdu_reply(dict(state))
    readback_notes = []
    if state.get("allergies"):
        readback_notes.append("Allergy noted: " + ", ".join(state["allergies"]) + ".")
    if customer.get("phone"):
        readback_notes.append(f"I have your phone as {customer['phone']}.")
    notes = (" " + " ".join(readback_notes)) if readback_notes else ""

    is_clear_yes = bool(cart.get("items")) and is_explicit_confirmation(user_message)
    if not cart.get("items"):
        return {"needs_confirmation": False, "order_status": None,
                "reply_text": "Your cart is empty. What would you like to order?"}

    if is_clear_yes:
        # Do NOT claim success here — save_order sets the real confirmation after DB write.
        reply = (
            "آرڈر محفوظ کیا جا رہا ہے…"
            if urdu_mode
            else "Placing your order now…"
        )
        return {
            "needs_confirmation": False,
            "order_status": "placed",
            "handoff": False,
            "handoff_reason": None,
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

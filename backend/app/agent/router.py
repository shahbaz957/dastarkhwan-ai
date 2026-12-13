import json
import re
from sqlalchemy.orm import Session
from app.agent.llm import invoke_llm_safely
from app.agent.nlu import plan_turn_with_llm
from app.agent.state import DastarkhwanAgentState


def router_node(state: DastarkhwanAgentState, db: Session | None = None) -> dict:
    """
    Classifies user message intent and, when DB is available, plans the turn
    using the LLM NLU planner once per turn so Urdu/Roman-Urdu/English phrasings
    work uniformly across add, edit, menu questions, and confirmations.
    """
    user_message = state.get("reply_text", "")
    msg_lower = user_message.lower().strip()

    # Fast deterministic routes for explicit non-order intents
    if "ord_" in msg_lower or any(k in msg_lower for k in (
        "order status", "order kahan", "track my order", "status bata",
        "آرڈر کہاں", "آرڈر کا اسٹیٹس", "اسٹیٹس بتاؤ",
    )):
        return {"intent": "status", "status_action": "status", "llm_plan": None}
    if any(k in msg_lower for k in (
        "cancel my order", "order cancel", "cancel kar", "radd kar",
        "آرڈر کینسل", "کینسل کر", "رد کر",
    )):
        return {"intent": "status", "status_action": "cancel", "llm_plan": None}
    if any(k in msg_lower for k in (
        "sab se zyada", "konsi dish biki", "most ordered", "sold most", "analytics",
        "سب سے زیادہ", "کونسی ڈش",
    )):
        return {"intent": "analytics", "llm_plan": None}
    if any(k in msg_lower for k in (
        "manager", "human", "insaan", "staff", "complaint", "special order",
        "مینیجر", "انسان", "اسٹاف", "شکایت",
    )):
        return {"intent": "complaint", "llm_plan": None}
    if any(k in msg_lower for k in (
        "table book", "table reserve", "reserve a table", "logo ki table", "table booking",
        "ٹیبل بک", "میز بک", "ٹیبل ریزرو",
    )):
        return {"intent": "booking", "llm_plan": None}
    if any(k in msg_lower for k in (
        "what did i add", "what is in my order", "what's in my order",
        "abhi kya kya", "abhi cart mein", "cart mein kya", "cart me kya",
        "کارٹ میں کیا", "میرا آرڈر کیا ہے",
    )):
        return {"intent": "cart", "llm_plan": None}

    if db is not None:
        plan = plan_turn_with_llm(user_message=user_message, state=state, db=db)
        if plan:
            intent_map = {
                "greeting": "greeting",
                "menu_question": "menu_question",
                "cart_action": "order",
                "clarify": "order",
                "confirm_order": "confirm",
                "reject_confirm": "confirm",
                "check_cart": "cart",
                "booking": "booking",
                "status": "status",
                "cancel_order": "status",
                "complaint": "complaint",
                "analytics": "analytics",
            }
            mapped = intent_map.get(plan.get("intent", ""), "order")
            update: dict = {"intent": mapped, "llm_plan": plan}
            if plan.get("intent") == "cancel_order":
                update["status_action"] = "cancel"
            elif plan.get("intent") == "status":
                update["status_action"] = "status"
            return update

    # Fallback if DB not passed or LLM unavailable
    if any(k in msg_lower for k in ("menu", "kya kya hai", "what do you have", "show dishes", "مینو")):
        return {"intent": "menu", "llm_plan": None}
    if "pickup" in msg_lower or "pick up" in msg_lower or "advance pickup" in msg_lower or "پک اپ" in msg_lower:
        return {"intent": "advance_pickup", "llm_plan": None}

    cleaned_words = re.sub(r"[^\w\u0600-\u06FF\s]", "", msg_lower).strip()
    if cleaned_words in {
        "hi", "hello", "hey", "salam", "assalam o alaikum", "assalamualaikum",
        "ہیلو", "سلام", "السلام علیکم", "اسلام علیکم", "آداب",
    }:
        return {"intent": "greeting", "llm_plan": None}

    if state.get("pending_item"):
        return {"intent": "order", "llm_plan": None}

    system_prompt = (
        "You are an intent classifier for Dastarkhwan AI, a Pakistani restaurant ordering and booking assistant. "
        "Classify into: greeting, order, menu, cart, booking, advance_pickup, status, complaint. "
        "Return ONLY JSON with key 'intent'."
    )
    res = invoke_llm_safely([f'User message: "{user_message}"'], system_prompt=system_prompt)
    intent = "order"
    try:
        clean_res = res.strip()
        if clean_res.startswith("```"):
            clean_res = clean_res.split("```")[1]
            if clean_res.startswith("json"):
                clean_res = clean_res[4:]
        candidate = json.loads(clean_res.strip()).get("intent", "order")
        if candidate in ("greeting", "order", "menu", "cart", "booking", "advance_pickup", "status", "complaint", "analytics"):
            intent = candidate
    except Exception:
        intent = "order"
    return {"intent": intent, "llm_plan": None}

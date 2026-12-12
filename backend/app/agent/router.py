import json
from app.agent.llm import invoke_llm_safely
from app.agent.state import DastarkhwanAgentState

def router_node(state: DastarkhwanAgentState) -> dict:
    """
    Classifies user message intent into one of:
    - order
    - menu
    - booking
    - advance_pickup
    - status
    - complaint
    """
    # Get last user message from state or input
    # In DastarkhwanAgentState, we can check recent messages or assume user message is passed
    user_message = state.get("reply_text", "") # Or extracted from last interaction
    msg_lower = user_message.lower()
    if any(k in msg_lower for k in (
        "cart", "basket", "what did i add", "what is in my order",
        "what's in my order", "abhi kya kya", "abhi cart mein", "cart mein kya",
        "cart me kya", "cart mein kya kya", "cart me kya kya",
    )):
        return {"intent": "cart"}
    if any(k in msg_lower for k in ("menu", "kya kya hai", "what do you have", "show dishes")):
        return {"intent": "menu"}
    if any(k in msg_lower for k in ("cancel my order", "order cancel", "cancel kar", "radd kar")):
        return {"intent": "status", "status_action": "cancel"}
    if "ord_" in msg_lower or any(k in msg_lower for k in ("order status", "order kahan", "track my order", "status bata")):
        return {"intent": "status", "status_action": "status"}
    if "pickup" in msg_lower or "pick up" in msg_lower or "advance pickup" in msg_lower:
        return {"intent": "advance_pickup"}
    if any(k in msg_lower for k in ("manager", "human", "insaan", "staff", "complaint", "special order")):
        return {"intent": "complaint"}
    if any(k in msg_lower for k in ("table book", "table reserve", "reserve a table", "logo ki table", "table booking")):
        return {"intent": "booking"}
    if any(k in msg_lower for k in ("sab se zyada", "konsi dish biki", "most ordered", "sold most", "analytics")):
        return {"intent": "analytics"}

    system_prompt = (
        "You are an intent classifier for Dastarkhwan AI, a Pakistani restaurant ordering and booking assistant. "
        "Classify the user's message into exactly one of these intents: "
        "order, menu, booking, advance_pickup, status, complaint. "
        "Return ONLY a JSON object with key 'intent'."
    )

    prompt = f"User message: \"{user_message}\""
    res = invoke_llm_safely([prompt], system_prompt=system_prompt)

    intent = "order" # default fallback
    try:
        # Clean markdown code blocks if any
        clean_res = res.strip()
        if clean_res.startswith("```"):
            clean_res = clean_res.split("```")[1]
            if clean_res.startswith("json"):
                clean_res = clean_res[4:]
        data = json.loads(clean_res.strip())
        intent = data.get("intent", "order")
    except Exception:
        msg_lower = user_message.lower()
        if any(k in msg_lower for k in ("table", "reserve", "booking", "miz", "bithana")):
            intent = "booking"
        elif any(k in msg_lower for k in ("menu", "list", "kya kya hai")):
            intent = "menu"
        elif any(k in msg_lower for k in ("status", "order kahan hai", "track", "ord_")):
            intent = "status"
        elif any(k in msg_lower for k in ("complaint", "help", "human", "insaan", "staff")):
            intent = "complaint"
        elif any(k in msg_lower for k in ("advance", "pickup", "kal ke liye")):
            intent = "advance_pickup"
        else:
            intent = "order"

    return {"intent": intent}

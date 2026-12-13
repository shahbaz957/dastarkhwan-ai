from app.agent.lang_prefs import wants_urdu_reply
from app.agent.state import DastarkhwanAgentState


def clarify_node(state: DastarkhwanAgentState) -> dict:
    """
    Handles clarification when a slot, size (half/full), or detail is ambiguous or missing.
    Increments clarification_count. If clarification_count >= 2, triggers staff handoff.
    """
    clarification_count = state.get("clarification_count", 0) + 1
    handoff = state.get("handoff", False)
    handoff_reason = state.get("handoff_reason", None)
    urdu_mode = wants_urdu_reply(dict(state))

    if clarification_count >= 2:
        handoff = True
        handoff_reason = "repeated_clarification"
        reply_text = (
            "معذرت، مجھے آپ کی بات سمجھنے میں مشکل ہو رہی ہے۔ میں آپ کو ہمارے اسٹاف سے جوڑ رہا ہوں۔"
            if urdu_mode
            else "Sorry, I'm having trouble understanding. Connecting you with our staff now."
        )
    else:
        reply_text = (
            "معذرت، کیا آپ واضح کر سکتے ہیں کہ ہاف کڑاہی چاہیے یا فل، یا ڈیل میں کون سی ڈرنک چاہیے؟"
            if urdu_mode
            else "Sorry — do you want half or full karahi, or which drink for the deal?"
        )

    return {
        "clarification_count": clarification_count,
        "reply_text": reply_text,
        "handoff": handoff,
        "handoff_reason": handoff_reason,
        "needs_confirmation": False,
    }

from app.agent.state import DastarkhwanAgentState

def clarify_node(state: DastarkhwanAgentState) -> dict:
    """
    Handles clarification when a slot, size (half/full), or detail is ambiguous or missing.
    Increments clarification_count. If clarification_count >= 2, triggers staff handoff.
    """
    clarification_count = state.get("clarification_count", 0) + 1
    handoff = state.get("handoff", False)
    handoff_reason = state.get("handoff_reason", None)

    if clarification_count >= 2:
        handoff = True
        handoff_reason = "repeated_clarification"
        reply_text = "Mujhe aapki baat samajhne mein mushkil ho rahi hai. Main aapko hamare staff se connect kar raha hoon."
    else:
        reply_text = "Maazrat, kya aap wazeh kar sakte hain — half karahi chahiye ya full, ya deal mein konsa drink?"

    return {
        "clarification_count": clarification_count,
        "reply_text": reply_text,
        "handoff": handoff,
        "handoff_reason": handoff_reason,
        "needs_confirmation": False
    }

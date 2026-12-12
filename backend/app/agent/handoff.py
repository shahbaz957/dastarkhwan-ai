from __future__ import annotations

from uuid import uuid4

from langgraph.types import interrupt
from sqlalchemy.orm import Session

from app.agent.state import DastarkhwanAgentState
from app.models import HandoffModel


def _serialize_transcript(state: DastarkhwanAgentState) -> list[dict]:
    """Return a JSON-serializable transcript from the available agent state."""
    transcript = state.get("transcript")
    if transcript is not None:
        return transcript

    serialized = []
    for message in state.get("messages", []):
        if isinstance(message, dict):
            serialized.append(message)
            continue

        content = getattr(message, "content", None)
        role = getattr(message, "type", None) or getattr(message, "role", None)
        if content is not None:
            serialized.append({"role": role or "unknown", "content": content})
        else:
            serialized.append({"role": "unknown", "content": str(message)})
    return serialized


def handoff_node(state: DastarkhwanAgentState, db: Session) -> dict:
    """Persist the handoff context and pause the graph for staff intervention."""
    session_id = state.get("session_id")
    if not session_id:
        raise ValueError("session_id is required to create a staff handoff")

    reason = state.get("handoff_reason") or "unspecified"
    transcript = _serialize_transcript(state)
    cart = state.get("cart") or {"items": [], "subtotal": 0, "tax": 0, "total": 0}

    # Reuse an open handoff on graph replay, which LangGraph performs on resume.
    handoff = (
        db.query(HandoffModel)
        .filter(
            HandoffModel.session_id == session_id,
            HandoffModel.status == "pending",
        )
        .order_by(HandoffModel.handoff_id.desc())
        .first()
    )
    if handoff is None:
        handoff = HandoffModel(
            handoff_id=f"ho_{uuid4().hex}",
            session_id=session_id,
            reason=reason,
            transcript=transcript,
            cart=cart,
            status="pending",
        )
        db.add(handoff)
    else:
        handoff.reason = reason
        handoff.transcript = transcript
        handoff.cart = cart

    db.commit()

    staff_action = interrupt(
        {
            "handoff_id": handoff.handoff_id,
            "session_id": session_id,
            "reason": reason,
            "transcript": transcript,
            "cart": cart,
            "status": "pending",
        }
    )

    action = (staff_action or {}).get("action") if isinstance(staff_action, dict) else None
    if action in ("approve", "modify"):
        if action == "modify" and isinstance(staff_action.get("cart"), dict):
            cart = staff_action["cart"]
        return {
            "handoff": False,
            "handoff_reason": reason,
            "cart": cart,
            "needs_confirmation": action == "modify",
            "reply_text": staff_action.get("reply_text") or "Staff ne approve kar diya hai, order continue karte hain.",
        }
    if action == "reject":
        return {"handoff": False, "needs_confirmation": False,
                "reply_text": staff_action.get("reply_text") or "Staff ne request reject kar di hai."}

    return {
        "handoff": True,
        "handoff_reason": reason,
        "needs_confirmation": False,
        "reply_text": (
            "I am connecting you to our staff so they can help with this directly. "
            "Your cart and this conversation go with you — no need to repeat anything."
        ),
    }

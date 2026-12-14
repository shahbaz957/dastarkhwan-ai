"""Resume staff handoffs for the tool-calling ordering agent (no LangGraph interrupt)."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from sqlalchemy.orm import Session

from app.agent.ordering_session import load_ordering_session, save_ordering_session


def _normalize_cart(raw: dict[str, Any] | None) -> dict[str, Any]:
    cart = deepcopy(raw) if isinstance(raw, dict) else {"items": [], "subtotal": 0, "tax": 0, "total": 0}
    cart.setdefault("items", [])
    cart.setdefault("subtotal", 0)
    cart.setdefault("tax", 0)
    cart.setdefault("total", 0)
    return cart


def resume_handoff_for_ordering_session(
    db: Session,
    *,
    session_id: str,
    action: str,
    cart: dict[str, Any] | None,
    saved_cart: dict[str, Any] | None,
    default_reply: str,
) -> str:
    blob = load_ordering_session(db, session_id)
    fallback_cart = _normalize_cart(saved_cart or blob.get("cart"))

    if action == "reject":
        blob["handoff"] = False
        blob["handoff_reason"] = None
        blob["handoff_id"] = None
        reply = "Staff ne request reject kar di hai."
    elif action == "modify":
        blob["cart"] = _normalize_cart(cart if cart is not None else fallback_cart)
        blob["handoff"] = False
        blob["handoff_reason"] = None
        blob["handoff_id"] = None
        blob["needs_confirmation"] = True
        reply = "Staff ne cart update ki hai — please confirm karein taake order place ho sake."
    else:  # approve
        if cart is not None:
            blob["cart"] = _normalize_cart(cart)
        blob["handoff"] = False
        blob["handoff_reason"] = None
        blob["handoff_id"] = None
        reply = default_reply

    messages = list(blob.get("messages") or [])
    messages.append({"role": "assistant", "content": reply})
    blob["messages"] = messages
    save_ordering_session(db, session_id, blob)
    return reply
"""Persist ordering-agent session state in the sessions table."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import SessionModel

EMPTY_CART: dict[str, Any] = {"items": [], "subtotal": 0, "tax": 0, "total": 0}


def _default_blob() -> dict[str, Any]:
    return {
        "cart": deepcopy(EMPTY_CART),
        "messages": [],
        "last_order_id": None,
        "needs_confirmation": False,
        "eta_minutes": None,
        "order_id": None,
        "order_status": None,
        "editing_order_id": None,
        "scheduled_for": None,
        "allergies": [],
        "handoff": False,
        "handoff_reason": None,
        "handoff_id": None,
        "recovery_verification_pending": False,
        "recovered_session": False,
        "customer": {"name": None, "phone": None},
    }


def load_ordering_session(db: Session, session_id: str) -> dict[str, Any]:
    row = db.query(SessionModel).filter(SessionModel.session_id == session_id).first()
    if row is None:
        return _default_blob()
    raw = row.cart if isinstance(row.cart, dict) else {}
    # Legacy: cart column was a plain cart payload
    if "cart" not in raw and ("items" in raw or raw == {}):
        blob = _default_blob()
        if raw:
            blob["cart"] = {
                "items": list(raw.get("items") or []),
                "subtotal": int(raw.get("subtotal", 0) or 0),
                "tax": int(raw.get("tax", 0) or 0),
                "total": int(raw.get("total", 0) or 0),
            }
        return blob
    blob = _default_blob()
    blob.update(
        {
            k: v
            for k, v in raw.items()
            if k
            in blob
            or k
            in (
                "messages",
                "editing_order_id",
                "scheduled_for",
                "allergies",
                "handoff",
                "handoff_reason",
                "handoff_id",
                "recovery_verification_pending",
                "recovered_session",
            )
        }
    )
    cart = raw.get("cart") or EMPTY_CART
    blob["cart"] = {
        "items": list(cart.get("items") or []),
        "subtotal": int(cart.get("subtotal", 0) or 0),
        "tax": int(cart.get("tax", 0) or 0),
        "total": int(cart.get("total", 0) or 0),
    }
    blob["messages"] = list(raw.get("messages") or [])
    return blob


def save_ordering_session(db: Session, session_id: str, blob: dict[str, Any]) -> None:
    payload = {
        "cart": blob.get("cart") or deepcopy(EMPTY_CART),
        "messages": list(blob.get("messages") or [])[-40:],
        "last_order_id": blob.get("last_order_id"),
        "needs_confirmation": bool(blob.get("needs_confirmation")),
        "eta_minutes": blob.get("eta_minutes"),
        "order_id": blob.get("order_id"),
        "order_status": blob.get("order_status"),
        "editing_order_id": blob.get("editing_order_id"),
        "scheduled_for": blob.get("scheduled_for"),
        "allergies": list(blob.get("allergies") or []),
        "handoff": bool(blob.get("handoff")),
        "handoff_reason": blob.get("handoff_reason"),
        "handoff_id": blob.get("handoff_id"),
        "recovery_verification_pending": bool(blob.get("recovery_verification_pending")),
        "recovered_session": bool(blob.get("recovered_session")),
        "customer": blob.get("customer") or {"name": None, "phone": None},
    }
    row = db.query(SessionModel).filter(SessionModel.session_id == session_id).first()
    now = datetime.now(timezone.utc).isoformat()
    if row is None:
        row = SessionModel(
            session_id=session_id,
            cart=payload,
            clarification_count=0,
            handoff=False,
            handoff_reason=None,
            last_interaction=now,
        )
        db.add(row)
    else:
        row.cart = payload
        row.last_interaction = now
    db.commit()

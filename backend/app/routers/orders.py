from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent.ordering_agent import confirm_session_order, ordering_agent_enabled
from app.agent.graph import graph_config, invoke_graph
from app.db import get_db
from app.models import OrderModel
from app.tools.orders import cancel_order, get_order_status


router = APIRouter()


class ConfirmRequest(BaseModel):
    session_id: str
    scheduled_for: str | None = None
    order_type: str | None = None


class BeginEditRequest(BaseModel):
    session_id: str


def _require_order_owner(order_id: str, session_id: str | None, db: Session) -> OrderModel:
    order = db.query(OrderModel).filter(OrderModel.order_id == order_id).first()
    if order is None or not session_id or not order.session_id or order.session_id != session_id:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


def _failed_confirmation(state: dict[str, Any]) -> dict[str, Any]:
    evaluation = state.get("verification", state.get("evaluation")) or {
        "passed": False,
        "mismatches": ["verification_missing"],
    }
    return {
        "order_id": None,
        "status": "rejected",
        "eta_minutes": state.get("eta_minutes"),
        "can_cancel": False,
        "can_change": False,
        "scheduled_for": state.get("scheduled_for"),
        "evaluation": {
            "passed": bool(evaluation.get("passed", False)),
            "mismatches": evaluation.get("mismatches", []),
        },
    }


@router.post("/orders/confirm")
def confirm_order(
    payload: ConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if ordering_agent_enabled():
        result = confirm_session_order(
            db,
            session_id=payload.session_id,
            channel="web",
            scheduled_for=payload.scheduled_for,
            order_type=payload.order_type,
        )
        if not result.get("order_id"):
            return result
        order = db.query(OrderModel).filter(OrderModel.order_id == result["order_id"]).first()
        if order is None:
            raise HTTPException(status_code=500, detail="Confirmed order was not persisted")
        return {
            "order_id": order.order_id,
            "status": order.status,
            "eta_minutes": order.eta_minutes,
            "can_cancel": order.status in ("placed", "accepted", "scheduled", "due_soon"),
            "can_change": order.status in ("placed", "accepted", "scheduled", "due_soon"),
            "scheduled_for": order.scheduled_for,
            "pickup_code": order.pickup_code,
            "order_type": order.order_type,
            "evaluation": {
                "passed": (order.evaluation or {}).get("passed", False),
                "mismatches": (order.evaluation or {}).get("mismatches", []),
            },
        }

    graph = getattr(request.app.state, "agent_graph", None)
    if graph is None:
        raise HTTPException(status_code=503, detail="Agent graph is not initialized")

    from app.agent.state import cart_as_payload

    config = graph_config(payload.session_id)
    snapshot = graph.get_state(config)
    state = snapshot.values or {}
    evaluation = state.get("verification", state.get("evaluation")) or {}
    cart_items = cart_as_payload(state).get("items", [])
    if (
        not state.get("needs_confirmation")
        or state.get("recovery_verification_pending")
        or evaluation.get("passed") is not True
        or not cart_items
    ):
        return _failed_confirmation(state)

    result = invoke_graph(
        graph,
        {
            "session_id": payload.session_id,
            "reply_text": "yes",
            "channel": state.get("channel", "web"),
        },
    )
    order_id = result.get("order_id")
    if not order_id:
        return _failed_confirmation(result)

    order = db.query(OrderModel).filter(OrderModel.order_id == order_id).first()
    if order is None:
        raise HTTPException(status_code=500, detail="Confirmed order was not persisted")
    return {
        "order_id": order.order_id,
        "status": order.status,
        "eta_minutes": order.eta_minutes,
        "can_cancel": order.status in ("placed", "accepted", "scheduled", "due_soon"),
        "can_change": order.status in ("placed", "accepted", "scheduled", "due_soon"),
        "scheduled_for": order.scheduled_for,
        "evaluation": {
            "passed": (order.evaluation or {}).get("passed", False),
            "mismatches": (order.evaluation or {}).get("mismatches", []),
        },
    }


@router.post("/orders/{order_id}/begin-edit")
def begin_edit_order(
    order_id: str,
    payload: BeginEditRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Load an existing order into the chat session cart (same order id on confirm)."""
    _require_order_owner(order_id, payload.session_id, db)
    if not ordering_agent_enabled():
        raise HTTPException(status_code=501, detail="Order edit is only supported with the tool-calling agent.")

    from app.agent.ordering_session import load_ordering_session, save_ordering_session
    from app.services.order_edit import begin_order_edit_session

    result = begin_order_edit_session(
        db,
        session_id=payload.session_id,
        order_id=order_id,
        load_session=load_ordering_session,
        save_session=save_ordering_session,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "Could not start order edit"))
    return result


@router.get("/orders/{order_id}")
def order_status(order_id: str, session_id: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    _require_order_owner(order_id, session_id, db)
    result, status_code = get_order_status(order_id, db, session_id=session_id)
    if status_code != 200:
        raise HTTPException(status_code=status_code, detail=result)
    return result


@router.post("/orders/{order_id}/cancel")
def cancel_existing_order(order_id: str, session_id: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    _require_order_owner(order_id, session_id, db)
    result, status_code = cancel_order(order_id, db, session_id=session_id)
    if status_code != 200:
        raise HTTPException(status_code=status_code, detail=result)
    return result

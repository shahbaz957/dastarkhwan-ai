from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent.graph import graph_config, invoke_graph
from app.db import get_db
from app.models import OrderModel
from app.tools.orders import cancel_order, get_order_status


router = APIRouter()


class ConfirmRequest(BaseModel):
    session_id: str


def _failed_confirmation(state: dict[str, Any]) -> dict[str, Any]:
    evaluation = state.get("verification", state.get("evaluation")) or {"passed": False, "mismatches": ["verification_missing"]}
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
    graph = getattr(request.app.state, "agent_graph", None)
    if graph is None:
        raise HTTPException(status_code=503, detail="Agent graph is not initialized")

    config = graph_config(payload.session_id)
    snapshot = graph.get_state(config)
    state = snapshot.values or {}
    evaluation = state.get("verification", state.get("evaluation")) or {}
    state_cart = state.get("cart") or []
    cart_items = state_cart.get("items", []) if isinstance(state_cart, dict) else state_cart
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


@router.get("/orders/{order_id}")
def order_status(order_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    result, status_code = get_order_status(order_id, db)
    if status_code != 200:
        raise HTTPException(status_code=status_code, detail=result)
    return result


@router.post("/orders/{order_id}/cancel")
def cancel_existing_order(order_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    result, status_code = cancel_order(order_id, db)
    if status_code != 200:
        raise HTTPException(status_code=status_code, detail=result)
    return result

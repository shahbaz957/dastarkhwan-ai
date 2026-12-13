from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.auth import require_admin
from app.agent.graph import invoke_graph
from app.db import get_db
from app.models import HandoffModel

router = APIRouter(dependencies=[Depends(require_admin)])

class HandoffPatch(BaseModel):
    action: str
    cart: dict[str, Any] | None = None
    reply_text: str | None = None


def _handoff_payload(handoff: HandoffModel) -> dict[str, Any]:
    return {
        "handoff_id": handoff.handoff_id,
        "session_id": handoff.session_id,
        "handoff_reason": handoff.reason,
        "reason": handoff.reason,
        "transcript": handoff.transcript or [],
        "cart": handoff.cart or {"items": [], "total": 0},
        "status": handoff.status,
        "action": handoff.action,
        "resumed": handoff.resumed,
        "reply_text": handoff.reply_text or "",
        "staff_reply": handoff.reply_text or "",
    }


@router.get("/admin/handoffs")
def list_handoffs(
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    query = db.query(HandoffModel)
    if status:
        query = query.filter(HandoffModel.status == status)
    handoffs = query.order_by(HandoffModel.handoff_id.desc()).all()
    return [_handoff_payload(h) for h in handoffs]


@router.patch("/admin/handoffs/{handoff_id}")
def patch_handoff(handoff_id: str, payload: HandoffPatch, request: Request,
                  db: Session = Depends(get_db)) -> dict[str, Any]:
    handoff = db.query(HandoffModel).filter(HandoffModel.handoff_id == handoff_id).first()
    if handoff is None:
        raise HTTPException(status_code=404, detail="Handoff not found")
    if handoff.status != "pending":
        raise HTTPException(status_code=409, detail="Handoff is already resolved")
    if payload.action not in ("approve", "reject", "modify"):
        raise HTTPException(status_code=422, detail="Unsupported handoff action")
    default_reply = (
        "Staff ne request reject kar di hai."
        if payload.action == "reject"
        else (
            "Staff ne order details modify kar ke approve kar di hain."
            if payload.action == "modify"
            else "Staff ne approve kar diya hai, order continue karte hain."
        )
    )
    custom_reply = (payload.reply_text or "").strip()
    reply = custom_reply or default_reply
    graph = getattr(request.app.state, "agent_graph", None)
    if graph is not None:
        try:
            from app.agent.graph import graph_config
            snapshot = graph.get_state(graph_config(handoff.session_id))
            has_interrupt = bool(getattr(snapshot, "tasks", None))
            if has_interrupt:
                resumed_result = invoke_graph(graph, {"session_id": handoff.session_id}, resume={
                    "action": payload.action, "cart": payload.cart, "reply_text": reply,
                })
                graph_reply = (resumed_result.get("reply_text") or "").strip()
                if not custom_reply and graph_reply:
                    reply = graph_reply
        except Exception:
            pass
    handoff.action = payload.action
    handoff.status = (
        "rejected" if payload.action == "reject" else ("modified" if payload.action == "modify" else "approved")
    )
    handoff.resumed = True
    handoff.reply_text = reply
    if payload.cart is not None:
        handoff.cart = payload.cart
    db.commit()
    return _handoff_payload(handoff)

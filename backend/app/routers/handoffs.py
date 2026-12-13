from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent.graph import invoke_graph
from app.agent.ordering_agent import ordering_agent_enabled
from app.auth import require_admin
from app.db import get_db
from app.models import HandoffModel
from app.services.handoff_resume import resume_handoff_for_ordering_session

router = APIRouter(dependencies=[Depends(require_admin)])


class HandoffPatch(BaseModel):
    action: str
    cart: dict[str, Any] | None = None
    reply_text: str | None = None


def _handoff_payload(handoff: HandoffModel) -> dict[str, Any]:
    transcript_lines: list[str] = []
    for msg in handoff.transcript or []:
        if isinstance(msg, dict):
            transcript_lines.append(f"{msg.get('role', 'unknown')}: {msg.get('content', '')}")
        else:
            transcript_lines.append(str(msg))
    cart = handoff.cart if isinstance(handoff.cart, dict) else {}
    if not cart.get("items"):
        cart = {**cart, "items": [], "subtotal": 0, "tax": 0, "total": 0}
    return {
        "handoff_id": handoff.handoff_id,
        "session_id": handoff.session_id,
        "handoff": True,
        "handoff_reason": handoff.reason,
        "reason": handoff.reason,
        "summary": handoff.reason,
        "transcript": transcript_lines,
        "cart": cart,
        "status": handoff.status,
        "action": handoff.action,
        "resumed": handoff.resumed,
        "reply_text": handoff.reply_text or "",
        "staff_reply": handoff.reply_text or "",
        "needs_confirmation": False,
        "order_id": None,
        "order_status": None,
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
def patch_handoff(
    handoff_id: str,
    payload: HandoffPatch,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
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

    cart_payload = payload.cart
    if payload.action == "modify" and cart_payload is None:
        cart_payload = handoff.cart if isinstance(handoff.cart, dict) else None

    resolved_reply: str | None = None

    if ordering_agent_enabled():
        resolved_reply = resume_handoff_for_ordering_session(
            db,
            session_id=handoff.session_id,
            action=payload.action,
            cart=cart_payload,
            saved_cart=handoff.cart if isinstance(handoff.cart, dict) else None,
            default_reply=reply,
        )
    else:
        graph = getattr(request.app.state, "agent_graph", None)
        if graph is None:
            raise HTTPException(status_code=503, detail="Agent graph is not initialized")
        try:
            from app.agent.graph import graph_config

            snapshot = graph.get_state(graph_config(handoff.session_id))
            has_interrupt = bool(getattr(snapshot, "tasks", None))
            if has_interrupt:
                resumed_result = invoke_graph(
                    graph,
                    {"session_id": handoff.session_id},
                    resume={
                        "action": payload.action,
                        "cart": cart_payload,
                        "reply_text": reply,
                    },
                )
                graph_reply = (resumed_result.get("reply_text") or "").strip()
                if graph_reply:
                    resolved_reply = graph_reply
        except Exception:
            pass
        if resolved_reply is None:
            resumed_result = invoke_graph(
                graph,
                {"session_id": handoff.session_id},
                resume={
                    "action": payload.action,
                    "cart": cart_payload,
                    "reply_text": reply,
                },
            )
            graph_reply = (resumed_result.get("reply_text") or "").strip()
            if graph_reply:
                resolved_reply = graph_reply

    handoff.action = payload.action
    handoff.status = (
        "rejected"
        if payload.action == "reject"
        else ("modified" if payload.action == "modify" else "approved")
    )
    handoff.resumed = True
    handoff.reply_text = custom_reply or resolved_reply or reply
    if cart_payload is not None:
        handoff.cart = cart_payload
    db.commit()
    return _handoff_payload(handoff)
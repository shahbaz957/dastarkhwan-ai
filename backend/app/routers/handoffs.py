from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.agent.graph import invoke_graph
from app.db import get_db
from app.models import HandoffModel

router = APIRouter()

class HandoffPatch(BaseModel):
    action: str
    cart: dict[str, Any] | None = None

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
    graph = getattr(request.app.state, "agent_graph", None)
    if graph is None:
        raise HTTPException(status_code=503, detail="Agent graph is not initialized")
    if payload.action == "modify" and payload.cart is None:
        raise HTTPException(status_code=422, detail="modify requires cart")
    reply = "Staff ne request reject kar di hai." if payload.action == "reject" else "Staff ne approve kar diya hai, order continue karte hain."
    resumed_result = invoke_graph(graph, {"session_id": handoff.session_id}, resume={
        "action": payload.action, "cart": payload.cart, "reply_text": reply,
    })
    handoff.action = payload.action
    handoff.status = "rejected" if payload.action == "reject" else "approved"
    handoff.resumed = True
    handoff.reply_text = resumed_result.get("reply_text") or reply
    if payload.cart is not None:
        handoff.cart = payload.cart
    db.commit()
    return {"handoff_id": handoff.handoff_id, "status": handoff.status,
            "action": handoff.action, "resumed": handoff.resumed,
            "reply_text": handoff.reply_text}

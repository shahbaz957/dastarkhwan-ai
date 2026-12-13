from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent.graph import invoke_graph
from app.agent.ordering_agent import ordering_agent_enabled, run_ordering_turn
from app.db import get_db
from app.models import AgentTraceModel


router = APIRouter()


class ChatRequest(BaseModel):
    session_id: str
    message: str
    channel: str
    interrupted: bool = False
    reply_language: str | None = None  # "ur" | "en"
    input_language: str | None = None  # "ur" | "en"


def _response_from_graph(result: dict[str, Any], session_id: str) -> dict[str, Any]:
    interrupt_events = result.get("__interrupt__", [])
    interrupt_payload = None
    if interrupt_events:
        interrupt_payload = getattr(interrupt_events[0], "value", None)

    cart_state = result.get("cart")
    if isinstance(cart_state, list):
        totals = result.get("cart_totals") or {}
        cart_response = {
            "items": cart_state,
            "subtotal": totals.get("subtotal", 0),
            "tax": totals.get("tax", 0),
            "total": totals.get("total", 0),
        }
    else:
        cart_response = cart_state or {"items": [], "subtotal": 0, "tax": 0, "total": 0}
    verification = result.get("verification", result.get("evaluation")) or {
        "passed": not cart_response["items"],
        "mismatches": [],
    }
    if not cart_response["items"] and not verification.get("mismatches"):
        verification = {**verification, "passed": True}

    return {
        "session_id": session_id,
        "reply_text": (
            "I am connecting you to our staff so they can help with this directly. "
            "Your cart and this conversation go with you — no need to repeat anything."
            if interrupt_payload
            else result.get("reply_text", "")
        ),
        "cart": cart_response,
        "needs_confirmation": bool(result.get("needs_confirmation", False)),
        "order_id": result.get("order_id"),
        "order_status": result.get("order_status"),
        "handoff": bool(result.get("handoff", False) or interrupt_payload),
        "handoff_reason": result.get("handoff_reason")
        or (interrupt_payload or {}).get("reason"),
        "clarification_count": result.get("clarification_count", 0),
        "eta_minutes": result.get("eta_minutes"),
        "scheduled_for": result.get("scheduled_for"),
        "recovered_session": bool(result.get("recovered_session", False)),
        "evaluation": verification,
    }


def _failure_category(response: dict[str, Any], message: str) -> str | None:
    evaluation = response.get("evaluation") or {}
    mismatches = " ".join(evaluation.get("mismatches", [])).lower()
    if "wrong_qty" in mismatches or "qty" in mismatches:
        return "wrong_qty"
    if "wrong_item" in mismatches or "item" in mismatches or "allergy_block" in mismatches:
        return "wrong_item"
    if response.get("clarification_count", 0) >= 2:
        return "repeated_clarification"
    if response.get("handoff"):
        return "unresolved"
    if "disconnect" in message.lower() or "disconnected" in message.lower():
        return "disconnect"
    return None


@router.post("/chat")
def chat(
    payload: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        if ordering_agent_enabled():
            response = run_ordering_turn(
                db,
                session_id=payload.session_id,
                message=payload.message,
                channel=payload.channel,
                reply_language=payload.reply_language,
            )
        else:
            graph = getattr(request.app.state, "agent_graph", None)
            if graph is None:
                raise HTTPException(status_code=503, detail="Agent graph is not initialized")
            result = invoke_graph(
                graph,
                {
                    "session_id": payload.session_id,
                    "reply_text": payload.message,
                    "channel": payload.channel,
                    "interrupted": payload.interrupted,
                    "reply_language": payload.reply_language,
                    "input_language": payload.input_language,
                },
            )
            response = _response_from_graph(result, payload.session_id)
    except HTTPException:
        raise
    except Exception as exc:
        db.add(
            AgentTraceModel(
                session_id=payload.session_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                user_message=payload.message,
                agent_reply="Unable to process chat turn",
                evaluation={
                    "passed": False,
                    "mismatches": ["chat_processing_error"],
                    "failure_category": "api_failure",
                },
                passed=False,
            )
        )
        db.commit()
        raise HTTPException(status_code=500, detail="Unable to process chat turn") from exc

    failure_category = _failure_category(response, payload.message)
    db.add(
        AgentTraceModel(
            session_id=payload.session_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            user_message=payload.message,
            agent_reply=response["reply_text"],
            evaluation={
                **(response.get("evaluation") or {}),
                **({"failure_category": failure_category} if failure_category else {}),
            },
            passed=(response.get("evaluation") or {}).get("passed", True) and failure_category is None,
        )
    )
    db.commit()
    return response

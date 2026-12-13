"""Shared logic for extended ordering-agent tools (testable without LLM)."""

from __future__ import annotations

from copy import deepcopy
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import HandoffModel
from app.routers.analytics import AnalyticsQuestion, query_analytics
from app.tools.cart import add_to_cart
from app.tools.totals import calculate_total
from app.tools.validators import validate_cart


def persist_staff_handoff(
    db: Session,
    *,
    session_id: str,
    reason: str,
    transcript: list[dict[str, Any]],
    cart: dict[str, Any],
) -> dict[str, Any]:
    handoff = (
        db.query(HandoffModel)
        .filter(HandoffModel.session_id == session_id, HandoffModel.status == "pending")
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
    return {
        "ok": True,
        "handoff": True,
        "handoff_id": handoff.handoff_id,
        "handoff_reason": reason,
    }


def verify_cart_payload(
    cart: dict[str, Any],
    menu_items_dict: dict[str, dict[str, Any]],
    allergies: list[str] | None = None,
) -> dict[str, Any]:
    validation = validate_cart(cart, menu_items_dict)
    allergy_errors: list[str] = []
    blocked = {str(a).lower() for a in allergies or []}
    for line in cart.get("items") or []:
        menu_item = menu_items_dict.get(line.get("item_id", ""), {})
        item_allergens = {str(a).lower() for a in menu_item.get("allergens") or []}
        hit = item_allergens & blocked
        if hit:
            allergy_errors.append(
                f"Allergy block: {line.get('name', line.get('item_id'))} contains {', '.join(sorted(hit))}"
            )
    if allergy_errors:
        validation = {
            **validation,
            "passed": False,
            "errors": list(validation.get("errors") or []) + allergy_errors,
            "mismatches": list(validation.get("mismatches") or []) + allergy_errors,
        }
    return validation


def recovery_snapshot(cart: dict[str, Any]) -> dict[str, Any]:
    items = cart.get("items") or []
    if not items:
        return {"ok": False, "error": "No saved cart to recover"}
    labels = []
    for line in items:
        labels.append(f"{line.get('qty', 1)}× {line.get('name', line.get('item_id'))}")
    return {
        "ok": True,
        "item_count": len(items),
        "total": cart.get("total", 0),
        "summary": ", ".join(labels),
    }


def analytics_answer(question: str, db: Session) -> dict[str, Any]:
    return query_analytics(AnalyticsQuestion(question=question), db)


def resolve_deal_main_id(main: str | None) -> str | None:
    if not main:
        return None
    t = main.lower().replace(" ", "_")
    if "beef" in t or "بیف" in main:
        return "beef_biryani"
    if "chicken" in t or "چکن" in main or t == "chicken_biryani":
        return "chicken_biryani"
    if t in ("beef_biryani", "chicken_biryani"):
        return t
    return None


def resolve_deal_drink_id(drink: str | None) -> str | None:
    if not drink:
        return None
    d = drink.lower().replace(" ", "_")
    if "pepsi" in d:
        return "pepsi_345ml"
    if "coke" in d or "coca" in d:
        return "coke_345ml"
    if "7" in d or "seven" in d or "sion" in d:
        return "sevenup_345ml"
    if d.endswith("345ml"):
        return d
    return drink.replace(" ", "_")


def resolve_deal_side_id(side: str | None) -> str | None:
    if not side:
        return None
    s = side.lower()
    if "salad" in s:
        return "fresh_salad"
    if "raita" in s:
        return "raita"
    return side.replace(" ", "_")


def apply_substitution_to_cart(
    cart: dict[str, Any],
    *,
    sold_out_item_id: str,
    substitute_item_id: str,
    menu_items_dict: dict[str, dict[str, Any]],
    db: Session,
    allergies: list[str] | None = None,
) -> dict[str, Any]:
    """Replace first cart line matching sold_out id, or add substitute if missing."""
    candidate = deepcopy(cart)
    sub = menu_items_dict.get(substitute_item_id)
    if not sub:
        return {"ok": False, "error": f"Unknown substitute item {substitute_item_id}"}
    items = candidate.get("items") or []
    replaced = False
    for line in items:
        if line.get("item_id") == sold_out_item_id:
            line["item_id"] = substitute_item_id
            line["name"] = sub.get("name", substitute_item_id)
            line["unit_price"] = int(sub.get("price", 0) or 0)
            line["line_total"] = line["qty"] * line["unit_price"]
            replaced = True
            break
    if not replaced:
        candidate = add_to_cart(
            candidate,
            item_id=substitute_item_id,
            name=sub.get("name", substitute_item_id),
            unit_price=int(sub.get("price", 0) or 0),
            qty=1,
            menu_items_dict=menu_items_dict,
            allergies=allergies,
        )
    else:
        candidate = calculate_total(candidate, db)
        evaluation = verify_cart_payload(candidate, menu_items_dict, allergies)
        candidate["evaluation"] = evaluation
    evaluation = candidate.get("evaluation") or verify_cart_payload(candidate, menu_items_dict, allergies)
    if not evaluation.get("passed", True):
        return {"ok": False, "evaluation": evaluation, "cart": cart}
    return {"ok": True, "cart": candidate, "substituted": substitute_item_id}
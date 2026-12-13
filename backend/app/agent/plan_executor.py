"""Apply LLM NLU plans with Python/DB guardrails (prices, stock, allergies)."""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.agent.nlu import prefers_urdu
from app.models import MenuItemModel
from app.tools.cart import add_to_cart, update_cart
from app.tools.eta import estimate_eta
from app.tools.totals import calculate_total


def _drink_catalog_text(menu_rows: list[MenuItemModel], urdu: bool) -> str:
    drinks = [m for m in menu_rows if m.id.endswith("_345ml") or "drink" in (m.category or "").lower()]
    if not drinks:
        drinks = [m for m in menu_rows if m.id in ("pepsi_345ml", "coke_345ml", "sevenup_345ml")]
    parts = [f"{d.name} (Rs {d.price:,})" for d in drinks]
    joined = "، ".join(parts) if urdu else ", ".join(parts)
    if urdu:
        return f"دستیاب ڈرنکس: {joined}۔ آپ کون سی شامل کروائیں گے؟"
    return f"Available drinks: {joined}. Which one should I add?"


def execute_llm_plan(
    state: dict[str, Any],
    plan: dict[str, Any],
    db: Session,
) -> dict[str, Any] | None:
    """Return an order-node style state update, or None to fall back to regex matching."""
    intent = plan.get("intent")
    user_message = state.get("reply_text", "")
    urdu = prefers_urdu(state, user_message)

    menu_rows = db.query(MenuItemModel).all()
    menu_dict = {
        m.id: {
            "id": m.id,
            "name": m.name,
            "price": m.price,
            "type": m.type,
            "modifiers": m.modifiers,
            "slots": m.slots,
            "allergens": m.allergens or [],
            "prep_time_minutes": m.prep_time_minutes,
        }
        for m in menu_rows
    }
    cart = state.get("cart") or {"items": [], "subtotal": 0, "tax": 0, "total": 0}
    allergies = list(state.get("allergies") or [])
    if plan.get("allergies"):
        for a in plan["allergies"]:
            if a not in allergies:
                allergies.append(a)

    if intent == "menu_question":
        reply = plan.get("reply_ur") if urdu else plan.get("reply_en")
        if not reply:
            reply = _drink_catalog_text(menu_rows, urdu)
        return {
            "cart": cart,
            "needs_confirmation": bool(cart.get("items")),
            "reply_text": reply,
            "interrupted": False,
            "allergies": allergies,
        }

    if intent == "clarify":
        kind = plan.get("clarify_kind")
        qty = plan.get("clarify_qty") or 1
        pending = kind if kind in ("biryani", "karahi", "deal_drink", "quantity") else "other"
        reply = plan.get("reply_ur") if urdu else plan.get("reply_en")
        if not reply:
            if pending == "biryani":
                reply = "چکن بریانی چاہیے یا بیف بریانی؟" if urdu else "Chicken or beef biryani?"
            elif pending == "karahi":
                reply = "ہاف کڑاہی چاہیے یا فل کڑاہی؟" if urdu else "Half or full karahi?"
            elif pending == "deal_drink":
                reply = _drink_catalog_text(menu_rows, urdu)
            else:
                reply = (
                    "براہ کرم مقدار یا ڈش واضح کریں۔"
                    if urdu
                    else "Please clarify the dish or quantity."
                )
        return {
            "cart": cart,
            "needs_confirmation": bool(cart.get("items")),
            "reply_text": reply,
            "pending_item": pending if pending in ("biryani", "karahi") else state.get("pending_item"),
            "pending_qty": qty,
            "interrupted": False,
            "allergies": allergies,
        }

    if intent != "cart_action":
        return None

    operations = plan.get("operations") or []
    if not operations:
        reply = plan.get("reply_ur") if urdu else plan.get("reply_en")
        if reply:
            return {
                "cart": cart,
                "needs_confirmation": bool(cart.get("items")),
                "reply_text": reply,
                "interrupted": False,
                "allergies": allergies,
            }
        return None

    updated = cart
    for op in operations:
        kind = op.get("op")
        if kind == "remove":
            idx = op.get("target_index")
            if idx is None and len(updated.get("items", [])) == 1:
                idx = 0
            if idx is not None:
                updated = update_cart(
                    updated,
                    item_index=int(idx),
                    remove=True,
                    menu_items_dict=menu_dict,
                    allergies=allergies,
                )
            continue

        if kind == "update":
            idx = op.get("target_index")
            if idx is None and len(updated.get("items", [])) == 1:
                idx = 0
            if idx is None:
                continue
            modifiers = dict(updated["items"][int(idx)].get("modifiers") or {})
            if op.get("spice_level"):
                modifiers["spice_level"] = op["spice_level"]
            if op.get("mayo") == "no_mayo":
                modifiers["mayo"] = "no_mayo"
            qty = op.get("qty")
            updated = update_cart(
                updated,
                item_index=int(idx),
                qty=qty,
                modifiers=modifiers,
                menu_items_dict=menu_dict,
                allergies=allergies,
            )
            continue

        if kind != "add":
            continue

        item_id = op.get("item_id")
        if not item_id or item_id not in menu_dict:
            return {
                "cart": cart,
                "needs_confirmation": bool(cart.get("items")),
                "reply_text": _drink_catalog_text(menu_rows, urdu)
                if re.search(r"بوتل|bottle|drink|مشروب", user_message, re.I)
                else (
                    "معذرت، یہ ڈش مینو میں نہیں ملی۔ براہ کرم دوبارہ بتائیں۔"
                    if urdu
                    else "Sorry, I could not match that menu item. Please say it again."
                ),
                "interrupted": False,
                "allergies": allergies,
            }

        row = next(m for m in menu_rows if m.id == item_id)
        if not row.available:
            return {
                "cart": updated,
                "needs_confirmation": False,
                "sold_out_item_id": row.id,
                "reply_text": (
                    f"معذرت، {row.name} اس وقت دستیاب نہیں ہے۔"
                    if urdu
                    else f"Sorry, {row.name} is sold out right now."
                ),
                "interrupted": False,
                "allergies": allergies,
            }

        qty = max(1, min(int(op.get("qty") or 1), 20))
        modifiers = {}
        if op.get("spice_level"):
            modifiers["spice_level"] = op["spice_level"]
        if op.get("mayo") == "no_mayo":
            modifiers["mayo"] = "no_mayo"
        selections = dict(op.get("selections") or {})
        if row.type == "deal" and not selections.get("drink"):
            return {
                "cart": updated,
                "needs_confirmation": bool(updated.get("items")),
                "reply_text": _drink_catalog_text(menu_rows, urdu),
                "pending_item": "deal_drink",
                "interrupted": False,
                "allergies": allergies,
            }

        updated = add_to_cart(
            updated,
            row.id,
            row.name,
            row.price,
            qty=qty,
            modifiers=modifiers,
            selections=selections,
            person_label=op.get("person_label"),
            menu_items_dict=menu_dict,
            allergies=allergies,
        )
        evaluation = updated.get("evaluation") or {}
        if evaluation.get("passed") is not True:
            errors = evaluation.get("errors") or evaluation.get("mismatches") or []
            return {
                "cart": cart,
                "needs_confirmation": False,
                "reply_text": errors[0] if errors else (
                    "یہ لائن شامل نہیں ہو سکی۔" if urdu else "I could not add that line."
                ),
                "interrupted": False,
                "allergies": allergies,
            }

    updated = calculate_total(updated, db)
    eta = estimate_eta(updated.get("items", []), db)
    note = plan.get("reply_ur") if urdu else plan.get("reply_en")
    readback = ", ".join(f"{line['qty']} {line['name']}" for line in updated.get("items", []))
    if note:
        reply_text = note
    elif readback:
        reply_text = (
            f"{readback} کارٹ میں شامل ہے۔ ٹیکس سمیت کل {updated.get('total', 0):,} روپے، تقریباً {eta} منٹ۔ کیا میں کنفرم کر دوں؟"
            if urdu
            else f"Cart: {readback}. Total Rs {updated.get('total', 0):,} including tax, about {eta} minutes. Shall I confirm?"
        )
    else:
        reply_text = (
            "کارٹ اپ ڈیٹ ہو گیا۔" if urdu else "Cart updated."
        )

    return {
        "cart": updated,
        "needs_confirmation": bool(updated.get("items")),
        "eta_minutes": eta,
        "reply_text": reply_text,
        "pending_item": None,
        "pending_qty": None,
        "interrupted": False,
        "allergies": allergies,
    }
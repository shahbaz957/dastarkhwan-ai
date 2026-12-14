"""Load an existing order into the session cart and apply cart updates back to that order."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import OrderItemModel, OrderModel
from app.ops.inventory import InsufficientStockError, reconcile_order_inventory
from app.services.confirm_order import EMPTY_CART
from app.tools.eta import estimate_eta
from app.tools.orders import get_order_status
from app.tools.totals import calculate_total


def cart_lines_from_order_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    for row in items:
        lines.append(
            {
                "item_id": row["item_id"],
                "name": row.get("name", row["item_id"]),
                "qty": int(row.get("qty", 1) or 1),
                "modifiers": dict(row.get("modifiers") or {}),
                "selections": dict(row.get("selections") or {}),
                "person_label": row.get("person_label"),
                "unit_price": int(row.get("unit_price", 0) or 0),
                "line_total": int(row.get("line_total", 0) or 0),
            }
        )
    return lines


def begin_order_edit_session(
    db: Session,
    *,
    session_id: str,
    order_id: str,
    load_session: Any,
    save_session: Any,
) -> dict[str, Any]:
    """Copy a changeable order into the session cart; confirm updates that order (no new id)."""
    detail, status_code = get_order_status(order_id, db, session_id=session_id)
    if status_code != 200:
        return {"ok": False, "error": detail.get("error", "Order not found"), "order_id": order_id}
    if not detail.get("can_change"):
        return {
            "ok": False,
            "error": f"Order {order_id} cannot be changed in status '{detail.get('status')}'.",
            "order_id": order_id,
        }

    blob = load_session(db, session_id)
    cart = calculate_total(
        {
            "items": cart_lines_from_order_items(detail.get("items") or []),
            "subtotal": 0,
            "tax": 0,
            "total": 0,
        },
        db,
    )
    blob["cart"] = cart
    blob["editing_order_id"] = order_id
    blob["last_order_id"] = order_id
    blob["order_id"] = order_id
    blob["order_status"] = detail.get("status")
    blob["needs_confirmation"] = True
    blob["eta_minutes"] = estimate_eta(cart.get("items") or [], db)
    save_session(db, session_id, blob)

    return {
        "ok": True,
        "editing_order_id": order_id,
        "order_id": order_id,
        "order_status": detail.get("status"),
        "cart": cart,
        "needs_confirmation": True,
        "eta_minutes": blob["eta_minutes"],
    }


def update_order_from_cart(
    db: Session,
    *,
    order_id: str,
    cart: dict[str, Any],
    channel: str = "web",
    session_id: str,
) -> dict[str, Any]:
    """Replace line items on an existing order owned by this customer session."""
    order = db.query(OrderModel).filter(OrderModel.order_id == order_id).first()
    if order is None or not session_id or order.session_id != session_id:
        return {"ok": False, "error": "Order not found", "order_id": order_id}

    if order.status not in ("placed", "accepted", "scheduled", "due_soon"):
        return {
            "ok": False,
            "error": f"Order cannot be changed in status '{order.status}'.",
            "order_id": order_id,
        }

    cart = calculate_total(deepcopy(cart or {}), db)
    items = list(cart.get("items") or [])
    if not items:
        return {"ok": False, "error": "Cart is empty — add items before confirming.", "order_id": order_id}

    previous_lines = (
        db.query(OrderItemModel).filter(OrderItemModel.order_id == order_id).all()
    )
    previous_snapshot = [
        OrderItemModel(
            order_id=order_id,
            item_id=line.item_id,
            name=line.name,
            qty=line.qty,
            modifiers=line.modifiers or {},
            selections=line.selections or {},
            person_label=line.person_label,
            unit_price=line.unit_price,
            line_total=line.line_total,
        )
        for line in previous_lines
    ]

    for line in previous_lines:
        db.delete(line)
    db.flush()

    for item in items:
        db.add(
            OrderItemModel(
                order_id=order_id,
                item_id=item["item_id"],
                name=item.get("name", item["item_id"]),
                qty=int(item.get("qty", 1) or 1),
                modifiers=item.get("modifiers") or {},
                selections=item.get("selections") or {},
                person_label=item.get("person_label"),
                unit_price=int(item.get("unit_price", 0) or 0),
                line_total=int(item.get("line_total", 0) or 0),
            )
        )
    db.flush()

    eta_minutes = estimate_eta(items, db)
    order.subtotal = int(cart.get("subtotal", 0) or 0)
    order.tax = int(cart.get("tax", 0) or 0)
    order.total = int(cart.get("total", 0) or 0)
    order.eta_minutes = eta_minutes
    order.channel = channel or order.channel

    history = list(order.status_history or [])
    history.append(
        {
            "status": order.status,
            "event": "order_updated",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    order.status_history = history
    order.evaluation = {
        "passed": True,
        "mismatches": [],
        "source": "order_edit",
    }

    try:
        reconcile_order_inventory(order, db, previous_lines=previous_snapshot)
        db.commit()
    except InsufficientStockError as exc:
        db.rollback()
        return {"ok": False, "error": str(exc), "order_id": order_id}
    except Exception as exc:
        db.rollback()
        return {"ok": False, "error": f"Could not update order: {exc}", "order_id": order_id}

    return {
        "ok": True,
        "order_id": order_id,
        "order_status": order.status,
        "eta_minutes": eta_minutes,
        "total": order.total,
        "updated": True,
    }
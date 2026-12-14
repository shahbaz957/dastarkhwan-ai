"""Persist a confirmed cart as an order (shared by agent tool and /orders/confirm)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import OrderItemModel, OrderModel
from app.ops.inventory import InsufficientStockError, deduct_order_inventory
from app.tools.eta import estimate_eta
from app.tools.totals import calculate_total
from app.tools.validators import mask_phone  # noqa: F401 — phone masking for order rows


EMPTY_CART: dict[str, Any] = {"items": [], "subtotal": 0, "tax": 0, "total": 0}


def place_order_from_cart(
    db: Session,
    *,
    cart: dict[str, Any],
    channel: str = "web",
    customer: dict[str, Any] | None = None,
    scheduled_for: str | None = None,
    pickup_code: str | None = None,
    order_type: str = "takeaway",
    start_preparing_at: str | None = None,
    session_id: str | None = None,
) -> dict[str, Any]:
    """
    Write order + line items, deduct inventory, return placement result.
    Does not clear the caller's cart — caller should empty session cart on success.
    """
    cart = calculate_total(dict(cart or {}), db)
    items = list(cart.get("items") or [])
    if not items:
        return {
            "ok": False,
            "error": "Cart is empty — add items before confirming.",
            "order_id": None,
        }

    eta_minutes = estimate_eta(items, db)
    order_id = f"ord_{uuid4().hex[:12]}"
    created_at = datetime.now(timezone.utc).isoformat()
    status = "scheduled" if scheduled_for else "placed"
    customer = customer or {}

    order = OrderModel(
        order_id=order_id,
        session_id=session_id,
        status=status,
        subtotal=int(cart.get("subtotal", 0) or 0),
        tax=int(cart.get("tax", 0) or 0),
        total=int(cart.get("total", 0) or 0),
        created_at=created_at,
        channel=channel or "web",
        scheduled_for=scheduled_for,
        start_preparing_at=start_preparing_at,
        eta_minutes=eta_minutes,
        customer_name=customer.get("name"),
        phone_masked=mask_phone(customer.get("phone")) if customer.get("phone") else None,
        order_type=order_type or ("pickup" if scheduled_for else "takeaway"),
        pickup_code=pickup_code,
        evaluation={"passed": True, "mismatches": [], "source": "user_confirm"},
        status_history=[{"status": status, "timestamp": created_at}],
    )
    db.add(order)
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
    try:
        db.flush()
        deduct_order_inventory(order, db)
        db.commit()
    except InsufficientStockError as exc:
        db.rollback()
        return {"ok": False, "error": str(exc), "order_id": None}
    except Exception as exc:
        db.rollback()
        return {"ok": False, "error": f"Could not place order: {exc}", "order_id": None}

    return {
        "ok": True,
        "order_id": order_id,
        "order_status": status,
        "eta_minutes": eta_minutes,
        "total": order.total,
        "scheduled_for": scheduled_for,
        "pickup_code": pickup_code,
    }

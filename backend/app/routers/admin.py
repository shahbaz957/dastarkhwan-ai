from datetime import datetime, timedelta, timezone
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.ops.inventory import restore_order_inventory
from app.models import AgentTraceModel, FeedbackModel, MenuItemModel, OrderModel


router = APIRouter()


class OrderPatch(BaseModel):
    status: str | None = None
    eta_minutes: int | None = None


class MenuPatch(BaseModel):
    available: bool | None = None
    price: int | None = None
    allergens: list[str] | None = None
    modifiers: list[dict[str, Any]] | None = None
    aliases: list[str] | None = None
    tags: list[str] | None = None
    prep_time_minutes: int | None = None
    slots: list[dict[str, Any]] | None = None


def _order_items(order: OrderModel) -> list[dict[str, Any]]:
    return [
        {
            "item_id": line.item_id,
            "name": line.name,
            "qty": line.qty,
            "modifiers": line.modifiers or {},
            "selections": line.selections or {},
            "person_label": line.person_label,
            "unit_price": line.unit_price,
            "line_total": line.line_total,
        }
        for line in order.items
    ]


def _can_modify(status: str) -> bool:
    return status in ("placed", "accepted", "scheduled", "due_soon")


def _queue_order(order: OrderModel) -> dict[str, Any]:
    data = {
        "order_id": order.order_id,
        "status": order.status,
        "items": _order_items(order),
        "subtotal": order.subtotal,
        "tax": order.tax,
        "total": order.total,
        "created_at": order.created_at,
        "channel": order.channel,
        "scheduled_for": order.scheduled_for,
        "eta_minutes": order.eta_minutes,
        "can_cancel": _can_modify(order.status),
        "can_change": _can_modify(order.status),
        "customer_name": order.customer_name,
        "phone_masked": order.phone_masked,
        "handoff": order.handoff,
        "evaluation": {
            "passed": (order.evaluation or {}).get("passed", False),
            "mismatches": (order.evaluation or {}).get("mismatches", []),
        },
        "order_type": order.order_type,
        "pickup_code": order.pickup_code,
    }
    if order.kitchen_summary:
        data["kitchen_summary"] = order.kitchen_summary
    return data


def _advance_pickup(order: OrderModel) -> dict[str, Any]:
    scheduled_for = order.scheduled_for
    start_preparing_at = order.start_preparing_at
    return {
        "order_id": order.order_id,
        "order_type": order.order_type,
        "status": order.status,
        "scheduled_for": scheduled_for,
        "start_preparing_at": start_preparing_at,
        "pickup_code": order.pickup_code,
        "customer_name": order.customer_name,
        "phone_masked": order.phone_masked,
        "items": _order_items(order),
        "total": order.total,
        "can_cancel": _can_modify(order.status),
        "can_change": _can_modify(order.status),
    }


@router.get("/admin/failures")
def get_admin_failures(db: Session = Depends(get_db)) -> dict[str, Any]:
    categories = (
        "wrong_item", "wrong_qty", "repeated_clarification", "api_failure", "disconnect", "unresolved"
    )
    counts = {category: 0 for category in categories}
    for trace in db.query(AgentTraceModel).filter(AgentTraceModel.passed.is_(False)).all():
        category = (trace.evaluation or {}).get("failure_category")
        if category in counts:
            counts[category] += 1
    feedback = db.query(FeedbackModel).all()
    average = round(sum(row.rating for row in feedback) / len(feedback), 1) if feedback else 0
    return {"failures_by_category": counts, "feedback_average": average}


@router.get("/admin/queue")
def get_admin_queue(db: Session = Depends(get_db)) -> dict[str, Any]:
    orders = (
        db.query(OrderModel)
        .filter(OrderModel.status.notin_(("cancelled", "picked_up", "completed")))
        .all()
    )
    now = datetime.now(timezone.utc)
    for order in orders:
        if order.status == "scheduled" and order.start_preparing_at:
            try:
                pickup = datetime.fromisoformat(order.scheduled_for)
                if pickup.tzinfo is None:
                    pickup = pickup.replace(tzinfo=timezone.utc)
                if timedelta(0) <= pickup - now <= timedelta(minutes=30):
                    order.status = "due_soon"
                    history = list(order.status_history or [])
                    history.append({"status": "due_soon", "timestamp": now.isoformat()})
                    order.status_history = history
            except (TypeError, ValueError):
                pass
    db.commit()
    orders.sort(
        key=lambda order: (
            0 if order.order_type == "pickup" and order.scheduled_for else 1,
            order.scheduled_for if order.order_type == "pickup" and order.scheduled_for else order.created_at,
        )
    )
    return {"orders": [_queue_order(order) for order in orders]}


@router.get("/admin/advance-pickups")
def get_advance_pickups(db: Session = Depends(get_db)) -> dict[str, Any]:
    orders = (
        db.query(OrderModel)
        .filter(
            OrderModel.order_type == "pickup",
            OrderModel.status.notin_(("cancelled", "picked_up", "completed")),
        )
        .all()
    )
    orders.sort(key=lambda order: order.scheduled_for or "")
    return {"advance_pickups": [_advance_pickup(order) for order in orders]}


@router.patch("/admin/orders/{order_id}")
def patch_admin_order(
    order_id: str,
    payload: OrderPatch,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    order = db.query(OrderModel).filter(OrderModel.order_id == order_id).first()
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    patch = payload.dict(exclude_unset=True)
    if "status" in patch and patch["status"] != order.status:
        allowed = {
            "scheduled": {"due_soon", "preparing", "cancelled", "no_show"},
            "due_soon": {"preparing", "cancelled", "no_show"},
            "placed": {"accepted", "preparing", "cancelled"},
            "accepted": {"preparing", "cancelled"},
            "preparing": {"ready_for_pickup"},
            "ready_for_pickup": {"picked_up", "no_show"},
        }
        if patch["status"] not in allowed.get(order.status, set()):
            raise HTTPException(status_code=409, detail=f"Invalid order status transition: {order.status} -> {patch['status']}")
        if patch["status"] == "cancelled":
            restore_order_inventory(order, db)
        order.status = patch["status"]
        history = list(order.status_history or [])
        history.append({"status": order.status, "timestamp": datetime.now(timezone.utc).isoformat()})
        order.status_history = history
    if "eta_minutes" in patch:
        order.eta_minutes = patch["eta_minutes"]
    order.can_cancel = _can_modify(order.status)
    order.can_change = _can_modify(order.status)
    db.commit()
    db.refresh(order)
    return {
        "order_id": order.order_id,
        "status": order.status,
        "eta_minutes": order.eta_minutes,
        "can_cancel": order.can_cancel,
        "can_change": order.can_change,
        "scheduled_for": order.scheduled_for,
        "items": _order_items(order),
        "subtotal": order.subtotal,
        "tax": order.tax,
        "total": order.total,
    }


@router.patch("/admin/menu/{item_id}")
def patch_menu_item(
    item_id: str,
    payload: MenuPatch,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    item = db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Menu item not found")

    for field, value in payload.dict(exclude_unset=True).items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    result = {
        "id": item.id,
        "name": item.name,
        "price": item.price,
        "category": item.category,
        "available": item.available,
        "allergens": item.allergens or [],
        "modifiers": item.modifiers or [],
        "type": item.type or "item",
        "aliases": item.aliases or [],
        "tags": item.tags or [],
        "prep_time_minutes": item.prep_time_minutes,
    }
    if item.slots:
        result["slots"] = item.slots
    return result

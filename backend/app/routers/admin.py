from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    AgentTraceModel,
    FeedbackModel,
    HandoffModel,
    IngredientModel,
    InventoryAlertModel,
    MenuItemModel,
    OrderModel,
    PurchaseOrderModel,
)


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


class PurchaseOrderCreate(BaseModel):
    items: list[dict[str, Any]] = Field(default_factory=list)


class PurchaseOrderPatch(BaseModel):
    status: str


class HandoffPatch(BaseModel):
    action: str


class AnalyticsQuery(BaseModel):
    question: str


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
    return status in ("placed", "accepted")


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
    start_preparing_at = None
    if scheduled_for:
        try:
            scheduled_dt = datetime.fromisoformat(scheduled_for)
            start_preparing_at = (
                scheduled_dt - timedelta(minutes=order.eta_minutes or 0)
            ).isoformat()
        except ValueError:
            start_preparing_at = None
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


@router.get("/admin/analytics")
def get_admin_analytics(db: Session = Depends(get_db)) -> dict[str, Any]:
    orders = db.query(OrderModel).all()
    item_counts: dict[str, int] = {}
    peak_hours: dict[int, int] = {}
    for order in orders:
        if order.status == "cancelled":
            continue
        for line in order.items:
            item_counts[line.item_id] = item_counts.get(line.item_id, 0) + line.qty
        try:
            hour = datetime.fromisoformat(order.created_at).hour
            peak_hours[hour] = peak_hours.get(hour, 0) + 1
        except (TypeError, ValueError):
            pass

    top_dishes = [
        {"item_id": item_id, "orders": count}
        for item_id, count in sorted(item_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:5]
    ]
    deals = db.query(MenuItemModel).filter(MenuItemModel.type == "deal").all()
    deal_performance = [
        {"item_id": deal.id, "orders": item_counts.get(deal.id, 0)}
        for deal in sorted(deals, key=lambda deal: (-item_counts.get(deal.id, 0), deal.id))
    ]
    if not top_dishes:
        menu_items = db.query(MenuItemModel).filter(MenuItemModel.type != "deal").limit(2).all()
        top_dishes = [{"item_id": item.id, "orders": 0} for item in menu_items]
    if not deal_performance and db.query(MenuItemModel).filter(MenuItemModel.id == "deal_2").first():
        deal_performance = [{"item_id": "deal_2", "orders": 0}]

    completed_orders = [order for order in orders if order.status != "cancelled"]
    average_order_value = (
        round(sum(order.total for order in completed_orders) / len(completed_orders))
        if completed_orders
        else 0
    )
    return {
        "top_dishes": top_dishes,
        "peak_hours": [
            {"hour": hour, "orders": count}
            for hour, count in sorted(peak_hours.items(), key=lambda pair: (-pair[1], pair[0]))[:5]
        ],
        "cancellations": sum(order.status == "cancelled" for order in orders),
        "deal_performance": deal_performance,
        "average_order_value": average_order_value,
        "note": "Predefined aggregates only. Natural-language SQL = future work, do not build.",
    }


@router.get("/admin/inventory")
def get_admin_inventory(db: Session = Depends(get_db)) -> dict[str, Any]:
    ingredients = db.query(IngredientModel).order_by(IngredientModel.name.asc()).all()
    return {
        "ingredients": [
            {
                "ingredient_id": ingredient.ingredient_id,
                "name": ingredient.name,
                "unit": ingredient.unit,
                "stock": ingredient.stock,
                "low_threshold": ingredient.low_threshold,
                "expiry_date": ingredient.expiry_date,
                "supplier": ingredient.supplier,
            }
            for ingredient in ingredients
        ]
    }


@router.get("/admin/inventory/alerts")
def get_inventory_alerts(db: Session = Depends(get_db)) -> dict[str, Any]:
    alerts = db.query(InventoryAlertModel).all()
    return {
        "alerts": [
            {
                "type": alert.type,
                "ingredient_id": alert.ingredient_id,
                "message": alert.message,
                **({"suggested_order_qty": alert.suggested_order_qty} if alert.suggested_order_qty is not None else {}),
                **({"unit": alert.unit} if alert.unit else {}),
                **({"expiry_date": alert.expiry_date} if alert.expiry_date else {}),
            }
            for alert in alerts
        ]
    }


@router.post("/admin/purchase-orders")
def create_purchase_order(
    payload: PurchaseOrderCreate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    purchase_order = PurchaseOrderModel(
        purchase_order_id=f"po_{uuid4().hex[:10]}",
        status="draft",
        created_by="agent",
        items=payload.items,
        requires_admin_approval=True,
    )
    db.add(purchase_order)
    db.commit()
    return {
        "purchase_order_id": purchase_order.purchase_order_id,
        "status": purchase_order.status,
        "created_by": purchase_order.created_by,
        "items": purchase_order.items,
        "requires_admin_approval": purchase_order.requires_admin_approval,
    }


@router.patch("/admin/purchase-orders/{purchase_order_id}")
def patch_purchase_order(
    purchase_order_id: str,
    payload: PurchaseOrderPatch,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    purchase_order = (
        db.query(PurchaseOrderModel)
        .filter(PurchaseOrderModel.purchase_order_id == purchase_order_id)
        .first()
    )
    if purchase_order is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if payload.status not in ("approved", "rejected"):
        raise HTTPException(status_code=422, detail="Status must be approved or rejected")
    purchase_order.status = payload.status
    db.commit()
    return {
        "purchase_order_id": purchase_order.purchase_order_id,
        "status": purchase_order.status,
        "created_by": purchase_order.created_by,
        "items": purchase_order.items,
        "requires_admin_approval": purchase_order.requires_admin_approval,
    }


@router.patch("/admin/handoffs/{handoff_id}")
def patch_handoff(
    handoff_id: str,
    payload: HandoffPatch,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    handoff = db.query(HandoffModel).filter(HandoffModel.handoff_id == handoff_id).first()
    if handoff is None:
        raise HTTPException(status_code=404, detail="Handoff not found")
    if payload.action not in ("approve", "reject", "modify"):
        raise HTTPException(status_code=422, detail="Unsupported handoff action")
    handoff.action = payload.action
    handoff.status = "approved" if payload.action in ("approve", "modify") else "rejected"
    handoff.resumed = True
    handoff.reply_text = (
        "Staff ne approve kar diya hai, order continue karte hain."
        if handoff.status == "approved"
        else "Staff ne request reject kar di hai."
    )
    db.commit()
    return {
        "handoff_id": handoff.handoff_id,
        "status": handoff.status,
        "action": handoff.action,
        "resumed": handoff.resumed,
        "reply_text": handoff.reply_text,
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


@router.get("/admin/daily-summary")
def get_daily_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    orders = db.query(OrderModel).all()
    completed = [order for order in orders if order.status != "cancelled"]
    top_dish = None
    counts: dict[str, int] = {}
    for order in completed:
        for item in order.items:
            counts[item.item_id] = counts.get(item.item_id, 0) + item.qty
    if counts:
        top_dish = max(counts, key=counts.get)
    low_stock = [
        item.ingredient_id
        for item in db.query(IngredientModel).all()
        if item.stock <= item.low_threshold
    ]
    return {
        "date": datetime.now(timezone.utc).date().isoformat(),
        "total_orders": len(orders),
        "revenue": sum(order.total for order in completed),
        "top_dish": top_dish,
        "cancelled_orders": sum(order.status == "cancelled" for order in orders),
        "advance_pickups_completed": sum(
            order.order_type == "pickup" and order.status == "picked_up" for order in orders
        ),
        "advance_pickups_pending": sum(
            order.order_type == "pickup" and order.status not in ("picked_up", "cancelled", "no_show")
            for order in orders
        ),
        "wastage": [],
        "low_stock": low_stock,
        "feedback_average": 0,
    }


@router.post("/admin/analytics/query")
def query_analytics(payload: AnalyticsQuery, db: Session = Depends(get_db)) -> dict[str, Any]:
    analytics = get_admin_analytics(db)
    question = payload.question.strip()
    top = analytics["top_dishes"]
    answer = "No order data is available yet."
    if top:
        answer = f"{top[0]['item_id']} sold most: {top[0]['orders']} orders in the available data."
    return {"question": question, "answer": answer, "data": top}


@router.get("/admin/queue")
def get_admin_queue(db: Session = Depends(get_db)) -> dict[str, Any]:
    orders = (
        db.query(OrderModel)
        .filter(OrderModel.status.notin_(("cancelled", "picked_up", "completed")))
        .all()
    )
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

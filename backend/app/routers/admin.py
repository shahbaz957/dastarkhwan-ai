from datetime import datetime, timedelta, timezone
import re
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.db import get_db
from app.ops.inventory import restore_order_inventory
from app.models import (
    AdminAuditLogModel,
    AgentTraceModel,
    FeedbackModel,
    IngredientModel,
    InventoryBlockModel,
    MenuItemModel,
    OrderModel,
    RecipeModel,
)
from app.tools.admin_tools import undo_audit_log


router = APIRouter(dependencies=[Depends(require_admin)])

# Admin UI uses shorter labels; map to persisted order statuses.
_UI_STATUS_ALIASES = {
    "ready": "ready_for_pickup",
    "completed": "picked_up",
}
_STATUS_FOR_CLIENT = {
    "ready_for_pickup": "ready",
    "picked_up": "completed",
}


def _normalize_status(status: str) -> str:
    return _UI_STATUS_ALIASES.get(status, status)


def _client_status(status: str) -> str:
    return _STATUS_FOR_CLIENT.get(status, status)


class OrderPatch(BaseModel):
    status: str | None = None
    eta_minutes: int | None = None
    scheduled_for: str | None = None


class MenuPatch(BaseModel):
    name: str | None = None
    category: str | None = None
    available: bool | None = None
    price: int | None = None
    allergens: list[str] | None = None
    modifiers: list[dict[str, Any]] | None = None
    type: str | None = None
    aliases: list[str] | None = None
    tags: list[str] | None = None
    prep_time_minutes: int | None = None
    slots: list[dict[str, Any]] | None = None


class MenuCreate(BaseModel):
    id: str | None = None
    name: str
    price: int
    category: str = "mains"
    available: bool = True
    allergens: list[str] = Field(default_factory=list)
    modifiers: list[dict[str, Any]] = Field(default_factory=list)
    type: str = "item"
    aliases: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    prep_time_minutes: int = 20
    slots: list[dict[str, Any]] = Field(default_factory=list)


class RecipeLine(BaseModel):
    ingredient_id: str
    qty: float


class RecipePut(BaseModel):
    lines: list[RecipeLine] = Field(default_factory=list)


def _menu_payload(item: MenuItemModel) -> dict[str, Any]:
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
        "status": _client_status(order.status),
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
        "status": _client_status(order.status),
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
        .filter(OrderModel.status.notin_(("cancelled", "picked_up", "completed", "no_show")))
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
    if "status" in patch:
        patch["status"] = _normalize_status(patch["status"])
    if "status" in patch and patch["status"] != order.status:
        allowed = {
            "scheduled": {"due_soon", "accepted", "preparing", "cancelled", "no_show"},
            "due_soon": {"accepted", "preparing", "cancelled", "no_show"},
            "placed": {"accepted", "preparing", "cancelled"},
            "accepted": {"preparing", "cancelled"},
            "preparing": {"ready", "ready_for_pickup", "cancelled"},
            "ready": {"completed", "picked_up", "no_show"},
            "ready_for_pickup": {"picked_up", "completed", "no_show", "cancelled"},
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
    if "scheduled_for" in patch:
        order.scheduled_for = patch["scheduled_for"]
    order.can_cancel = _can_modify(order.status)
    order.can_change = _can_modify(order.status)
    db.commit()
    db.refresh(order)
    return {
        "order_id": order.order_id,
        "status": _client_status(order.status),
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
    return _menu_payload(item)


@router.post("/admin/menu")
def create_menu_item(
    payload: MenuCreate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    raw_id = (payload.id or payload.name).strip().lower()
    item_id = re.sub(r"[^a-z0-9]+", "_", raw_id).strip("_")
    if not item_id:
        raise HTTPException(status_code=422, detail="Valid name or id is required")
    if db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first():
        raise HTTPException(status_code=409, detail="Menu item already exists")
    item = MenuItemModel(
        id=item_id,
        name=payload.name.strip(),
        price=max(0, int(payload.price)),
        category=payload.category.strip() or "mains",
        available=payload.available,
        allergens=payload.allergens,
        modifiers=payload.modifiers,
        type=payload.type or "item",
        aliases=payload.aliases,
        tags=payload.tags,
        prep_time_minutes=max(1, int(payload.prep_time_minutes)),
        slots=payload.slots or None,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _menu_payload(item)


@router.delete("/admin/menu/{item_id}")
def delete_menu_item(
    item_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    item = db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Menu item not found")
    db.query(RecipeModel).filter(RecipeModel.item_id == item_id).delete()
    db.query(InventoryBlockModel).filter(InventoryBlockModel.menu_item_id == item_id).delete()
    db.delete(item)
    db.commit()
    return {"ok": True, "id": item_id}


@router.get("/admin/recipes/{item_id}")
def get_item_recipe(item_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    if db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first() is None:
        raise HTTPException(status_code=404, detail="Menu item not found")
    rows = db.query(RecipeModel).filter(RecipeModel.item_id == item_id).all()
    ingredients = {
        ing.ingredient_id: ing
        for ing in db.query(IngredientModel).all()
    }
    return {
        "item_id": item_id,
        "lines": [
            {
                "ingredient_id": row.ingredient_id,
                "name": ingredients[row.ingredient_id].name if row.ingredient_id in ingredients else row.ingredient_id,
                "unit": ingredients[row.ingredient_id].unit if row.ingredient_id in ingredients else "",
                "qty": row.qty,
            }
            for row in rows
        ],
    }


@router.put("/admin/recipes/{item_id}")
def put_item_recipe(
    item_id: str,
    payload: RecipePut,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first() is None:
        raise HTTPException(status_code=404, detail="Menu item not found")
    for line in payload.lines:
        if (
            db.query(IngredientModel)
            .filter(IngredientModel.ingredient_id == line.ingredient_id)
            .first()
            is None
        ):
            raise HTTPException(
                status_code=404,
                detail=f"Ingredient '{line.ingredient_id}' not found",
            )
        if line.qty <= 0:
            raise HTTPException(status_code=422, detail="Recipe quantity must be > 0")
    db.query(RecipeModel).filter(RecipeModel.item_id == item_id).delete()
    for line in payload.lines:
        db.add(RecipeModel(item_id=item_id, ingredient_id=line.ingredient_id, qty=line.qty))
    db.commit()
    return get_item_recipe(item_id, db)


@router.delete("/admin/recipes/{item_id}")
def delete_item_recipe(item_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    deleted = db.query(RecipeModel).filter(RecipeModel.item_id == item_id).delete()
    db.commit()
    return {"ok": True, "item_id": item_id, "deleted": deleted}


@router.get("/admin/orders")
def list_all_orders(
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    order_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    query = db.query(OrderModel)
    if status:
        query = query.filter(OrderModel.status == status)
    if order_type:
        query = query.filter(OrderModel.order_type == order_type)
    orders = query.order_by(OrderModel.created_at.desc()).all()
    if q:
        needle = q.strip().lower()
        orders = [
            o
            for o in orders
            if needle in (o.order_id or "").lower()
            or needle in (o.customer_name or "").lower()
            or needle in (o.pickup_code or "").lower()
        ]
    return {"orders": [_queue_order(order) for order in orders]}


@router.get("/admin/traces")
def list_agent_traces(
    passed: bool | None = Query(default=None),
    failure_category: str | None = Query(default=None),
    session_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    query = db.query(AgentTraceModel)
    if passed is not None:
        query = query.filter(AgentTraceModel.passed.is_(passed))
    if session_id:
        query = query.filter(AgentTraceModel.session_id == session_id)
    rows = query.order_by(AgentTraceModel.id.desc()).limit(limit).all()
    if failure_category:
        rows = [
            row
            for row in rows
            if (row.evaluation or {}).get("failure_category") == failure_category
        ]
    return {
        "traces": [
            {
                "id": row.id,
                "session_id": row.session_id,
                "timestamp": row.timestamp,
                "user_message": row.user_message,
                "agent_reply": row.agent_reply,
                "evaluation": row.evaluation or {},
                "passed": row.passed,
            }
            for row in rows
        ]
    }


@router.get("/admin/audit-logs")
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rows = (
        db.query(AdminAuditLogModel)
        .order_by(AdminAuditLogModel.id.desc())
        .limit(limit)
        .all()
    )
    return {
        "logs": [
            {
                "id": row.id,
                "actor": row.actor,
                "agent_name": row.agent_name,
                "tool_name": row.tool_name,
                "entity_type": row.entity_type,
                "entity_id": row.entity_id,
                "action": row.action,
                "summary": row.summary,
                "before_state": row.before_state or {},
                "after_state": row.after_state or {},
                "undone": row.undone,
                "created_at": row.created_at,
            }
            for row in rows
        ]
    }


@router.post("/admin/audit-logs/{log_id}/undo")
def post_undo_audit_log(
    log_id: int,
    db: Session = Depends(get_db),
    admin_user: str = Depends(require_admin),
) -> dict[str, Any]:
    try:
        return undo_audit_log(db, log_id, actor=admin_user)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

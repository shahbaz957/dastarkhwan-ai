from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    FeedbackModel,
    IngredientModel,
    InventoryAlertModel,
    InventoryTransactionModel,
    OrderModel,
    PurchaseOrderModel,
)
from app.ops.inventory import InsufficientStockError, adjust_inventory, refresh_expiry_alerts
from app.ops.purchasing import draft_purchase_order


router = APIRouter()


class InventoryAdjustment(BaseModel):
    action: str | None = None
    operation: str | None = None
    type: str | None = None
    qty: float | None = None
    quantity: float | None = None


class PurchaseOrderRequest(BaseModel):
    ingredient_id: str | None = None
    items: list[dict[str, Any]] = Field(default_factory=list)


class PurchaseOrderStatusPatch(BaseModel):
    status: str


def _purchase_order_payload(order: PurchaseOrderModel) -> dict[str, Any]:
    return {
        "purchase_order_id": order.purchase_order_id,
        "status": order.status,
        "created_by": order.created_by,
        "items": order.items or [],
        "requires_admin_approval": order.requires_admin_approval,
    }


@router.get("/admin/inventory")
def get_inventory(db: Session = Depends(get_db)) -> dict[str, Any]:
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


@router.post("/admin/inventory/{ingredient_id}/adjust")
def post_inventory_adjustment(
    ingredient_id: str,
    payload: InventoryAdjustment,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ingredient = (
        db.query(IngredientModel)
        .filter(IngredientModel.ingredient_id == ingredient_id)
        .first()
    )
    if ingredient is None:
        raise HTTPException(status_code=404, detail="Ingredient not found")

    action = payload.action or payload.operation or payload.type
    qty = payload.qty if payload.qty is not None else payload.quantity
    if action is None or qty is None:
        raise HTTPException(status_code=422, detail="action and qty are required")
    try:
        adjust_inventory(ingredient, action=action, qty=qty, db=db)
        db.commit()
    except (ValueError, InsufficientStockError) as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.refresh(ingredient)
    return {
        "ingredient_id": ingredient.ingredient_id,
        "stock": ingredient.stock,
        "action": action,
    }


@router.get("/admin/inventory/alerts")
def get_inventory_alerts(db: Session = Depends(get_db)) -> dict[str, Any]:
    refresh_expiry_alerts(db)
    db.commit()
    alerts = db.query(InventoryAlertModel).order_by(InventoryAlertModel.id.asc()).all()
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
def post_purchase_order(
    payload: PurchaseOrderRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        order = draft_purchase_order(db, ingredient_id=payload.ingredient_id)
        db.commit()
        db.refresh(order)
    except Exception:
        db.rollback()
        raise
    return _purchase_order_payload(order)


@router.patch("/admin/purchase-orders/{purchase_order_id}")
def patch_purchase_order(
    purchase_order_id: str,
    payload: PurchaseOrderStatusPatch,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    order = (
        db.query(PurchaseOrderModel)
        .filter(PurchaseOrderModel.purchase_order_id == purchase_order_id)
        .first()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if payload.status not in ("approved", "rejected"):
        raise HTTPException(status_code=422, detail="Status must be approved or rejected")
    order.status = payload.status
    order.requires_admin_approval = False
    db.commit()
    db.refresh(order)
    return _purchase_order_payload(order)


@router.get("/admin/daily-summary")
def get_daily_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    orders = db.query(OrderModel).all()
    completed = [order for order in orders if order.status != "cancelled"]
    item_counts: dict[str, int] = {}
    for order in completed:
        for line in order.items:
            item_counts[line.item_id] = item_counts.get(line.item_id, 0) + line.qty
    feedback = db.query(FeedbackModel).all()
    transactions = db.query(InventoryTransactionModel).filter(
        InventoryTransactionModel.action == "wastage"
    ).all()
    wastage_by_ingredient: dict[str, float] = {}
    units = {
        ingredient.ingredient_id: ingredient.unit
        for ingredient in db.query(IngredientModel).all()
    }
    for transaction in transactions:
        wastage_by_ingredient[transaction.ingredient_id] = (
            wastage_by_ingredient.get(transaction.ingredient_id, 0) + transaction.qty
        )
    return {
        "date": datetime.now(timezone.utc).date().isoformat(),
        "total_orders": len(orders),
        "revenue": sum(order.total for order in completed),
        "top_dish": max(item_counts, key=item_counts.get) if item_counts else None,
        "cancelled_orders": sum(order.status == "cancelled" for order in orders),
        "advance_pickups_completed": sum(
            order.order_type == "pickup" and order.status == "picked_up" for order in orders
        ),
        "advance_pickups_pending": sum(
            order.order_type == "pickup" and order.status not in ("picked_up", "cancelled", "no_show")
            for order in orders
        ),
        "wastage": [
            {"ingredient_id": ingredient_id, "qty": qty, "unit": units.get(ingredient_id)}
            for ingredient_id, qty in sorted(wastage_by_ingredient.items())
        ],
        "low_stock": [
            ingredient.ingredient_id
            for ingredient in db.query(IngredientModel).all()
            if ingredient.stock < ingredient.low_threshold
        ],
        "feedback_average": (
            round(sum(row.rating for row in feedback) / len(feedback), 1) if feedback else 0
        ),
    }

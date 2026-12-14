from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.db import get_db
from app.models import (
    FeedbackModel,
    IngredientModel,
    InventoryAlertModel,
    InventoryTransactionModel,
    OrderModel,
    PurchaseOrderModel,
    RecipeModel,
)
from app.ops.inventory import InsufficientStockError, adjust_inventory, refresh_expiry_alerts
from app.ops.purchasing import draft_purchase_order


router = APIRouter(dependencies=[Depends(require_admin)])


class InventoryAdjustment(BaseModel):
    action: str | None = None
    operation: str | None = None
    type: str | None = None
    qty: float | None = None
    quantity: float | None = None


class PurchaseOrderRequest(BaseModel):
    ingredient_id: str | None = None
    items: list[dict[str, Any]] = Field(default_factory=list)


class InventoryCreate(BaseModel):
    ingredient_id: str
    name: str
    unit: str = "kg"
    stock: float = 0.0
    low_threshold: float = 5.0
    expiry_date: str | None = None
    supplier: str | None = None


class InventoryPatch(BaseModel):
    name: str | None = None
    unit: str | None = None
    low_threshold: float | None = None
    expiry_date: str | None = None
    supplier: str | None = None


class PurchaseOrderStatusPatch(BaseModel):
    status: str | None = None
    items: list[dict[str, Any]] | None = None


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


@router.post("/admin/inventory")
def create_ingredient(
    payload: InventoryCreate,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ing_id = payload.ingredient_id.strip().lower().replace(" ", "_")
    if not ing_id:
        raise HTTPException(status_code=422, detail="ingredient_id is required")
    if db.query(IngredientModel).filter(IngredientModel.ingredient_id == ing_id).first():
        raise HTTPException(status_code=409, detail="Ingredient already exists")
    ingredient = IngredientModel(
        ingredient_id=ing_id,
        name=payload.name.strip(),
        unit=payload.unit.strip() or "kg",
        stock=max(0.0, float(payload.stock)),
        low_threshold=max(0.0, float(payload.low_threshold)),
        expiry_date=payload.expiry_date or None,
        supplier=payload.supplier or None,
    )
    db.add(ingredient)
    db.commit()
    db.refresh(ingredient)
    return {
        "ingredient_id": ingredient.ingredient_id,
        "name": ingredient.name,
        "unit": ingredient.unit,
        "stock": ingredient.stock,
        "low_threshold": ingredient.low_threshold,
        "expiry_date": ingredient.expiry_date,
        "supplier": ingredient.supplier,
    }


@router.patch("/admin/inventory/{ingredient_id}")
def patch_ingredient(
    ingredient_id: str,
    payload: InventoryPatch,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ingredient = (
        db.query(IngredientModel)
        .filter(IngredientModel.ingredient_id == ingredient_id)
        .first()
    )
    if ingredient is None:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    for field, value in payload.dict(exclude_unset=True).items():
        if field == "low_threshold" and value is not None:
            setattr(ingredient, field, max(0.0, float(value)))
        else:
            setattr(ingredient, field, value)
    db.commit()
    db.refresh(ingredient)
    return {
        "ingredient_id": ingredient.ingredient_id,
        "name": ingredient.name,
        "unit": ingredient.unit,
        "stock": ingredient.stock,
        "low_threshold": ingredient.low_threshold,
        "expiry_date": ingredient.expiry_date,
        "supplier": ingredient.supplier,
    }


@router.delete("/admin/inventory/{ingredient_id}")
def delete_ingredient(
    ingredient_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ingredient = (
        db.query(IngredientModel)
        .filter(IngredientModel.ingredient_id == ingredient_id)
        .first()
    )
    if ingredient is None:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    used_in_recipe = db.query(RecipeModel).filter(RecipeModel.ingredient_id == ingredient_id).first()
    if used_in_recipe:
        raise HTTPException(
            status_code=409,
            detail="Ingredient is used in a recipe. Remove it from recipes before deleting.",
        )
    db.query(InventoryAlertModel).filter(InventoryAlertModel.ingredient_id == ingredient_id).delete()
    db.delete(ingredient)
    db.commit()
    return {"ok": True, "ingredient_id": ingredient_id}


@router.get("/admin/purchase-orders")
def list_purchase_orders(db: Session = Depends(get_db)) -> dict[str, Any]:
    orders = (
        db.query(PurchaseOrderModel)
        .order_by(PurchaseOrderModel.purchase_order_id.desc())
        .all()
    )
    return {"purchase_orders": [_purchase_order_payload(order) for order in orders]}


@router.get("/admin/purchase-orders/{purchase_order_id}")
def get_purchase_order(
    purchase_order_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    order = (
        db.query(PurchaseOrderModel)
        .filter(PurchaseOrderModel.purchase_order_id == purchase_order_id)
        .first()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return _purchase_order_payload(order)


@router.post("/admin/purchase-orders")
def post_purchase_order(
    payload: PurchaseOrderRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        if payload.items:
            from uuid import uuid4
            order = PurchaseOrderModel(
                purchase_order_id=f"po_{uuid4().hex[:10]}",
                status="draft",
                created_by="admin",
                items=payload.items,
                requires_admin_approval=True,
            )
            db.add(order)
            db.commit()
            db.refresh(order)
            return _purchase_order_payload(order)
        order = draft_purchase_order(db, ingredient_id=payload.ingredient_id)
        if not order.items:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="All ingredients are sufficiently stocked — no purchase order is needed right now.",
            )
        db.commit()
        db.refresh(order)
    except HTTPException:
        raise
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
    patch = payload.dict(exclude_unset=True)
    if "items" in patch and patch["items"] is not None:
        if order.status != "draft":
            raise HTTPException(status_code=409, detail="Can only edit line items while PO is in draft")
        order.items = patch["items"]
    if "status" in patch and patch["status"] is not None:
        next_status = patch["status"]
        if next_status == order.status:
            raise HTTPException(status_code=409, detail="Purchase order status has already been set")
        if next_status not in ("approved", "rejected", "received"):
            raise HTTPException(status_code=422, detail="Status must be approved, rejected, or received")
        if next_status == "received":
            if order.status != "approved":
                raise HTTPException(status_code=409, detail="Only approved purchase orders can be marked received")
            receipt_lines = []
            for line in order.items or []:
                if not isinstance(line, dict):
                    raise HTTPException(status_code=422, detail="Purchase order lines must be objects")
                ing_id = line.get("ingredient_id")
                try:
                    qty = float(line.get("qty"))
                except (TypeError, ValueError):
                    raise HTTPException(status_code=422, detail="Purchase order quantities must be positive numbers") from None
                if not isinstance(ing_id, str) or not ing_id.strip() or qty <= 0:
                    raise HTTPException(status_code=422, detail="Each purchase order line needs an ingredient and positive quantity")
                ing = (
                    db.query(IngredientModel)
                    .filter(IngredientModel.ingredient_id == ing_id)
                    .first()
                )
                if ing is None:
                    raise HTTPException(status_code=409, detail=f"Ingredient '{ing_id}' not found")
                receipt_lines.append((ing, qty))
            try:
                for ing, qty in receipt_lines:
                    adjust_inventory(ing, action="in", qty=qty, db=db)
            except (ValueError, InsufficientStockError) as exc:
                db.rollback()
                raise HTTPException(status_code=409, detail=str(exc)) from exc
        order.status = next_status
        order.requires_admin_approval = False
    db.commit()
    db.refresh(order)
    return _purchase_order_payload(order)


@router.delete("/admin/purchase-orders/{purchase_order_id}")
def delete_purchase_order(
    purchase_order_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    order = (
        db.query(PurchaseOrderModel)
        .filter(PurchaseOrderModel.purchase_order_id == purchase_order_id)
        .first()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if order.status not in ("draft", "rejected"):
        raise HTTPException(status_code=409, detail="Only draft or rejected purchase orders can be deleted")
    db.delete(order)
    db.commit()
    return {"ok": True, "purchase_order_id": purchase_order_id}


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

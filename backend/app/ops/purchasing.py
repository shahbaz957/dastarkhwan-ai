from __future__ import annotations

from datetime import datetime, timedelta
from math import ceil
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import IngredientModel, InventoryAlertModel, InventoryTransactionModel, PurchaseOrderModel


def _suggested_qty(db: Session, ingredient: IngredientModel) -> int:
    since = (datetime.now(ZoneInfo("Asia/Karachi")) - timedelta(days=7)).isoformat()
    transactions = (
        db.query(InventoryTransactionModel)
        .filter(
            InventoryTransactionModel.ingredient_id == ingredient.ingredient_id,
            InventoryTransactionModel.action.in_(("order_deduction", "order_restore")),
            InventoryTransactionModel.created_at >= since,
        )
        .all()
    )
    usage = sum(
        txn.qty if txn.action == "order_deduction" else -txn.qty
        for txn in transactions
    )
    projected_weekly_usage = max(0.0, usage)
    to_threshold = max(0.0, ingredient.low_threshold - ingredient.stock)
    return max(1, ceil(projected_weekly_usage + to_threshold))


def draft_purchase_order(
    db: Session,
    *,
    ingredient_id: str | None = None,
) -> PurchaseOrderModel:
    """Create an admin-approval-required draft from active low-stock alerts."""
    query = db.query(InventoryAlertModel).filter(InventoryAlertModel.type == "low_stock")
    if ingredient_id:
        query = query.filter(InventoryAlertModel.ingredient_id == ingredient_id)
    alerts = query.order_by(InventoryAlertModel.ingredient_id.asc()).all()

    already_drafted: set[str] = set()
    drafts = (
        db.query(PurchaseOrderModel)
        .filter(PurchaseOrderModel.status == "draft")
        .all()
    )
    for draft in drafts:
        already_drafted.update(
            row.get("ingredient_id")
            for row in (draft.items or [])
            if isinstance(row, dict) and row.get("ingredient_id")
        )

    # Collect low-stock ingredient IDs from BOTH active alerts AND live ingredient stock
    candidate_ids: list[str] = []
    seen_ids: set[str] = set()
    suggested_by_id: dict[str, float] = {}
    for alert in alerts:
        if alert.ingredient_id not in seen_ids:
            seen_ids.add(alert.ingredient_id)
            candidate_ids.append(alert.ingredient_id)
            if alert.suggested_order_qty:
                suggested_by_id[alert.ingredient_id] = alert.suggested_order_qty

    live_query = db.query(IngredientModel).filter(
        IngredientModel.stock <= IngredientModel.low_threshold
    )
    if ingredient_id:
        live_query = live_query.filter(IngredientModel.ingredient_id == ingredient_id)
    for ing in live_query.order_by(IngredientModel.ingredient_id.asc()).all():
        if ing.ingredient_id not in seen_ids:
            seen_ids.add(ing.ingredient_id)
            candidate_ids.append(ing.ingredient_id)

    items = []
    for cid in candidate_ids:
        if cid in already_drafted:
            continue
        ingredient = (
            db.query(IngredientModel)
            .filter(IngredientModel.ingredient_id == cid)
            .first()
        )
        if ingredient is None:
            continue
        qty = suggested_by_id.get(cid) or _suggested_qty(db, ingredient)
        items.append(
            {
                "ingredient_id": ingredient.ingredient_id,
                "name": ingredient.name,
                "qty": qty,
                "unit": ingredient.unit,
                "supplier": ingredient.supplier or "Default Supplier",
                "reason": "below safe stock threshold",
            }
        )

    if not items and drafts:
        return drafts[-1]

    purchase_order = PurchaseOrderModel(
        purchase_order_id=f"po_{uuid4().hex[:10]}",
        status="draft",
        created_by="agent",
        items=items,
        requires_admin_approval=True,
    )
    db.add(purchase_order)
    db.flush()
    return purchase_order

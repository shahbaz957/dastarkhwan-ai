from __future__ import annotations

from datetime import date, datetime, timedelta
from math import ceil
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.models import (
    IngredientModel,
    InventoryAlertModel,
    InventoryBlockModel,
    InventoryTransactionModel,
    MenuItemModel,
    OrderItemModel,
    OrderModel,
    RecipeModel,
)


class InsufficientStockError(ValueError):
    """Raised when a confirmed order needs more ingredients than are available."""


def _local_today() -> date:
    return datetime.now(ZoneInfo("Asia/Karachi")).date()


def _recipe_rows(db: Session, item_id: str) -> list[tuple[str, float]]:
    rows = db.query(RecipeModel).filter(RecipeModel.item_id == item_id).all()
    if rows:
        return [(row.ingredient_id, float(row.qty)) for row in rows]
    item = db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first()
    return [
        (row["ingredient_id"], float(row["qty"]))
        for row in ((item.recipe or []) if item else [])
    ]


def _event_recorded(order: OrderModel, event: str) -> bool:
    return any(row.get("event") == event for row in (order.status_history or []) if isinstance(row, dict))


def _record_order_event(order: OrderModel, event: str) -> None:
    history = list(order.status_history or [])
    history.append({"event": event, "timestamp": datetime.now(ZoneInfo("Asia/Karachi")).isoformat()})
    order.status_history = history


def _find_menu_items_for_ingredient(db: Session, ingredient_id: str) -> list[MenuItemModel]:
    ids = {
        row[0]
        for row in db.query(RecipeModel.item_id)
        .filter(RecipeModel.ingredient_id == ingredient_id)
        .distinct()
        .all()
    }
    items = db.query(MenuItemModel).all()
    for item in items:
        if any(recipe.get("ingredient_id") == ingredient_id for recipe in (item.recipe or [])):
            ids.add(item.id)
    return [item for item in items if item.id in ids]


def _block_dishes(db: Session, ingredient: IngredientModel, reason: str) -> None:
    for item in _find_menu_items_for_ingredient(db, ingredient.ingredient_id):
        existing = (
            db.query(InventoryBlockModel)
            .filter(
                InventoryBlockModel.menu_item_id == item.id,
                InventoryBlockModel.ingredient_id == ingredient.ingredient_id,
            )
            .first()
        )
        any_prior_inventory_block = (
            db.query(InventoryBlockModel)
            .filter(InventoryBlockModel.menu_item_id == item.id)
            .first()
            is not None
        )
        # Preserve manual sold-out states; only mark items this service actually blocks.
        if not item.available and not any_prior_inventory_block and existing is None:
            continue
        if existing is None:
            prior_available = item.available
        else:
            prior_available = existing.prior_available
        if db.get_bind().dialect.name == "postgresql":
            stmt = pg_insert(InventoryBlockModel).values(
                menu_item_id=item.id, ingredient_id=ingredient.ingredient_id,
                reason=reason, prior_available=prior_available
            )
            db.execute(stmt.on_conflict_do_update(
                constraint="uq_inventory_block_item_ingredient", set_={"reason": reason}
            ))
        elif existing is None:
            db.add(InventoryBlockModel(menu_item_id=item.id,
                                       ingredient_id=ingredient.ingredient_id,
                                       reason=reason, prior_available=prior_available))
            db.flush()
        else:
            existing.reason = reason
        item.available = False


def _unblock_dishes_for_ingredient(db: Session, ingredient: IngredientModel) -> None:
    for item in _find_menu_items_for_ingredient(db, ingredient.ingredient_id):
        block = (
            db.query(InventoryBlockModel)
            .filter(
                InventoryBlockModel.menu_item_id == item.id,
                InventoryBlockModel.ingredient_id == ingredient.ingredient_id,
            )
            .first()
        )
        prior_available = block.prior_available if block is not None else True
        removed = (
            db.query(InventoryBlockModel)
            .filter(
                InventoryBlockModel.menu_item_id == item.id,
                InventoryBlockModel.ingredient_id == ingredient.ingredient_id,
            )
            .delete(synchronize_session=False)
        )
        remaining = (
            db.query(InventoryBlockModel)
            .filter(InventoryBlockModel.menu_item_id == item.id)
            .first()
        )
        if removed and remaining is None:
            item.available = prior_available


def _upsert_alert(
    db: Session,
    *,
    alert_type: str,
    ingredient: IngredientModel,
    message: str,
    suggested_order_qty: float | None = None,
    expiry_date: str | None = None,
) -> InventoryAlertModel:
    alert = (
        db.query(InventoryAlertModel)
        .filter(
            InventoryAlertModel.type == alert_type,
            InventoryAlertModel.ingredient_id == ingredient.ingredient_id,
        )
        .first()
    )
    if alert is None:
        alert = InventoryAlertModel(
            type=alert_type,
            ingredient_id=ingredient.ingredient_id,
            message=message,
            suggested_order_qty=suggested_order_qty,
            unit=ingredient.unit,
            expiry_date=expiry_date,
        )
        db.add(alert)
    else:
        alert.message = message
        alert.suggested_order_qty = suggested_order_qty
        alert.unit = ingredient.unit
        alert.expiry_date = expiry_date
    return alert


def _suggested_reorder_qty(db: Session, ingredient: IngredientModel) -> int:
    since = datetime.now(ZoneInfo("Asia/Karachi")) - timedelta(days=7)
    transactions = (
        db.query(InventoryTransactionModel)
        .filter(
            InventoryTransactionModel.ingredient_id == ingredient.ingredient_id,
            InventoryTransactionModel.action == "order_deduction",
            InventoryTransactionModel.created_at >= since.isoformat(),
        )
        .all()
    )
    recent_usage = sum(txn.qty for txn in transactions)
    daily_usage = recent_usage / 7
    return max(1, ceil(daily_usage * 7 + ingredient.low_threshold - ingredient.stock))


def _refresh_ingredient_state(db: Session, ingredient: IngredientModel) -> None:
    today = _local_today()
    expired = bool(ingredient.expiry_date and ingredient.expiry_date < today.isoformat())
    if ingredient.stock <= 0 or expired:
        reason = "expired" if expired else "out_of_stock"
        _block_dishes(db, ingredient, reason)
    else:
        _unblock_dishes_for_ingredient(db, ingredient)

    if ingredient.stock < ingredient.low_threshold:
        message = (
            f"{ingredient.name} low: {ingredient.stock:g} {ingredient.unit} left, "
            f"threshold {ingredient.low_threshold:g} {ingredient.unit}"
        )
        _upsert_alert(
            db,
            alert_type="low_stock",
            ingredient=ingredient,
            message=message,
            suggested_order_qty=_suggested_reorder_qty(db, ingredient),
        )
        db.flush()
        from app.ops.purchasing import draft_purchase_order

        draft_purchase_order(db, ingredient_id=ingredient.ingredient_id)
    else:
        (
            db.query(InventoryAlertModel)
            .filter(
                InventoryAlertModel.type == "low_stock",
                InventoryAlertModel.ingredient_id == ingredient.ingredient_id,
            )
            .delete(synchronize_session=False)
        )


def refresh_expiry_alerts(db: Session, *, today: date | None = None) -> None:
    today = today or _local_today()
    for ingredient in db.query(IngredientModel).order_by(IngredientModel.ingredient_id).with_for_update().all():
        if not ingredient.expiry_date:
            continue
        try:
            expiry = date.fromisoformat(ingredient.expiry_date)
        except ValueError:
            continue
        days_left = (expiry - today).days
        if days_left >= 0 and ingredient.stock > 0:
            _unblock_dishes_for_ingredient(db, ingredient)
        if days_left > 2:
            db.query(InventoryAlertModel).filter(
                InventoryAlertModel.type == "expiry",
                InventoryAlertModel.ingredient_id == ingredient.ingredient_id,
            ).delete(synchronize_session=False)
        if days_left <= 2:
            if days_left < 0:
                message = f"{ingredient.name} expired on {expiry.isoformat()}"
                _block_dishes(db, ingredient, "expired")
            else:
                message = f"{ingredient.name} expires in {days_left} days"
                if ingredient.stock <= 0:
                    _block_dishes(db, ingredient, "out_of_stock")
            _upsert_alert(
                db,
                alert_type="expiry",
                ingredient=ingredient,
                message=message,
                expiry_date=expiry.isoformat(),
            )
    db.flush()


def _requirements_for_lines(db: Session, lines: list) -> dict[str, float]:
    requirements: dict[str, float] = {}
    for line in lines:
        item_id = getattr(line, "item_id", None) or line.get("item_id")  # type: ignore[union-attr]
        qty = int(getattr(line, "qty", None) or line.get("qty", 1) or 1)  # type: ignore[union-attr]
        for ingredient_id, recipe_qty in _recipe_rows(db, item_id):
            requirements[ingredient_id] = requirements.get(ingredient_id, 0.0) + recipe_qty * qty
    return requirements


def reconcile_order_inventory(
    order: OrderModel,
    db: Session,
    *,
    previous_lines: list[OrderItemModel],
) -> None:
    """
    After order line items were swapped in place: restore stock for removed lines
    (when this order had already deducted inventory), then deduct for the new lines.
    """
    was_deducted = _event_recorded(order, "inventory_deducted") and not _event_recorded(
        order, "inventory_restored"
    )
    before = _requirements_for_lines(db, previous_lines)
    after = _requirements_for_lines(db, list(order.items))
    timestamp = datetime.now(ZoneInfo("Asia/Karachi")).isoformat()

    if was_deducted and before:
        for ingredient_id, qty in before.items():
            ingredient = (
                db.query(IngredientModel).filter(IngredientModel.ingredient_id == ingredient_id).first()
            )
            if ingredient is None:
                continue
            ingredient.stock += qty
            db.add(
                InventoryTransactionModel(
                    ingredient_id=ingredient_id,
                    order_id=order.order_id,
                    action="order_edit_restore",
                    qty=qty,
                    created_at=timestamp,
                )
            )
            _refresh_ingredient_state(db, ingredient)

    if after:
        ingredients: dict[str, IngredientModel] = {}
        for ingredient_id, needed in after.items():
            ingredient = (
                db.query(IngredientModel).filter(IngredientModel.ingredient_id == ingredient_id).first()
            )
            if ingredient is None:
                raise ValueError(f"Recipe ingredient is missing from inventory: {ingredient_id}")
            if ingredient.stock < needed:
                raise InsufficientStockError(
                    f"Insufficient {ingredient.name}: need {needed:g} {ingredient.unit}, "
                    f"have {ingredient.stock:g} {ingredient.unit}"
                )
            ingredients[ingredient_id] = ingredient

        for ingredient_id, needed in after.items():
            ingredient = ingredients[ingredient_id]
            ingredient.stock -= needed
            db.add(
                InventoryTransactionModel(
                    ingredient_id=ingredient_id,
                    order_id=order.order_id,
                    action="order_edit_deduct",
                    qty=needed,
                    created_at=timestamp,
                )
            )
            _refresh_ingredient_state(db, ingredient)
        if not was_deducted:
            _record_order_event(order, "inventory_deducted")

    refresh_expiry_alerts(db)
    db.flush()


def deduct_order_inventory(order: OrderModel, db: Session) -> None:
    """Deduct recipe quantities once for a newly confirmed order."""
    if _event_recorded(order, "inventory_deducted"):
        return
    lines = db.query(OrderItemModel).filter(OrderItemModel.order_id == order.order_id).all()
    requirements: dict[str, float] = {}
    for line in lines:
        for ingredient_id, recipe_qty in _recipe_rows(db, line.item_id):
            requirements[ingredient_id] = requirements.get(ingredient_id, 0.0) + recipe_qty * line.qty

    ingredients: dict[str, IngredientModel] = {}
    locked = {row.ingredient_id: row for row in db.query(IngredientModel).order_by(IngredientModel.ingredient_id).with_for_update().all()}
    for ingredient_id, needed in sorted(requirements.items()):
        ingredient = locked.get(ingredient_id)
        if ingredient is None:
            raise ValueError(f"Recipe ingredient is missing from inventory: {ingredient_id}")
        if ingredient.expiry_date and ingredient.expiry_date < _local_today().isoformat():
            raise InsufficientStockError(f"{ingredient.name} has expired")
        if ingredient.stock < needed:
            raise InsufficientStockError(
                f"Insufficient {ingredient.name}: need {needed:g} {ingredient.unit}, "
                f"have {ingredient.stock:g} {ingredient.unit}"
            )
        ingredients[ingredient_id] = ingredient

    timestamp = datetime.now(ZoneInfo("Asia/Karachi")).isoformat()
    for ingredient_id, needed in requirements.items():
        ingredient = ingredients[ingredient_id]
        ingredient.stock -= needed
        db.add(
            InventoryTransactionModel(
                ingredient_id=ingredient_id,
                order_id=order.order_id,
                action="order_deduction",
                qty=needed,
                created_at=timestamp,
            )
        )
        _refresh_ingredient_state(db, ingredient)
    _record_order_event(order, "inventory_deducted")
    refresh_expiry_alerts(db)
    db.flush()


def restore_order_inventory(order: OrderModel, db: Session) -> None:
    """Restore recipe quantities when cancellation is allowed before preparing."""
    if order.status not in ("placed", "accepted", "scheduled", "due_soon"):
        return
    if not _event_recorded(order, "inventory_deducted") or _event_recorded(order, "inventory_restored"):
        return

    lines = db.query(OrderItemModel).filter(OrderItemModel.order_id == order.order_id).all()
    requirements: dict[str, float] = {}
    for line in lines:
        for ingredient_id, recipe_qty in _recipe_rows(db, line.item_id):
            requirements[ingredient_id] = requirements.get(ingredient_id, 0.0) + recipe_qty * line.qty

    timestamp = datetime.now(ZoneInfo("Asia/Karachi")).isoformat()
    for ingredient_id, qty in requirements.items():
        ingredient = db.query(IngredientModel).filter(IngredientModel.ingredient_id == ingredient_id).first()
        if ingredient is None:
            continue
        ingredient.stock += qty
        db.add(
            InventoryTransactionModel(
                ingredient_id=ingredient_id,
                order_id=order.order_id,
                action="order_restore",
                qty=qty,
                created_at=timestamp,
            )
        )
        _refresh_ingredient_state(db, ingredient)
    _record_order_event(order, "inventory_restored")
    refresh_expiry_alerts(db)
    db.flush()


def adjust_inventory(
    ingredient: IngredientModel,
    *,
    action: str,
    qty: float,
    db: Session,
) -> IngredientModel:
    if qty <= 0:
        raise ValueError("qty must be greater than zero")
    if action not in ("in", "out", "wastage"):
        raise ValueError("action must be in, out, or wastage")
    if action == "in":
        ingredient.stock += qty
    else:
        if ingredient.stock < qty:
            raise InsufficientStockError("Adjustment exceeds current stock")
        ingredient.stock -= qty
    db.add(
        InventoryTransactionModel(
            ingredient_id=ingredient.ingredient_id,
            action=action,
            qty=qty,
            created_at=datetime.now(ZoneInfo("Asia/Karachi")).isoformat(),
        )
    )
    _refresh_ingredient_state(db, ingredient)
    refresh_expiry_alerts(db)
    db.flush()
    return ingredient

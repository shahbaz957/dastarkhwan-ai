from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import re
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import (
    AdminAuditLogModel,
    AgentTraceModel,
    FeedbackModel,
    HandoffModel,
    IngredientModel,
    InventoryTransactionModel,
    MenuItemModel,
    OrderModel,
    PurchaseOrderModel,
    RecipeModel,
    ReservationModel,
)
from app.ops.inventory import adjust_inventory
from app.ops.purchasing import draft_purchase_order as ops_draft_purchase_order


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_expired(expiry_date: str | None) -> bool:
    if not expiry_date:
        return False
    try:
        dt = datetime.fromisoformat(expiry_date)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt < datetime.now(timezone.utc)
    except (TypeError, ValueError):
        return False


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


# ---------------------------------------------------------------------------
# Audit Log & 1-Click Undo
# ---------------------------------------------------------------------------

def record_audit_log(
    db: Session,
    *,
    actor: str,
    tool_name: str,
    entity_type: str,
    action: str,
    summary: str,
    agent_name: str | None = None,
    entity_id: str | None = None,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
) -> AdminAuditLogModel:
    entry = AdminAuditLogModel(
        actor=actor,
        agent_name=agent_name,
        tool_name=tool_name,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        summary=summary,
        before_state=before_state or {},
        after_state=after_state or {},
        undone=False,
        created_at=_now_iso(),
    )
    db.add(entry)
    db.flush()
    return entry


def undo_audit_log(db: Session, log_id: int, actor: str = "admin") -> dict[str, Any]:
    entry = db.query(AdminAuditLogModel).filter(AdminAuditLogModel.id == log_id).first()
    if entry is None:
        raise ValueError("Audit log entry not found")
    if entry.undone:
        raise ValueError("Audit log entry is already undone")

    before = entry.before_state or {}
    if entry.entity_type == "menu_item" and entry.entity_id:
        item = db.query(MenuItemModel).filter(MenuItemModel.id == entry.entity_id).first()
        if entry.action == "create_deal" and item:
            db.delete(item)
        elif item:
            for field in ("available", "price", "prep_time_minutes", "aliases"):
                if field in before:
                    setattr(item, field, before[field])
        else:
            raise ValueError("Menu item no longer exists")
    elif entry.entity_type == "order" and entry.entity_id:
        order = db.query(OrderModel).filter(OrderModel.order_id == entry.entity_id).first()
        if not order:
            raise ValueError("Order no longer exists")
        for field in ("status", "eta_minutes"):
            if field in before:
                setattr(order, field, before[field])
    elif entry.entity_type == "ingredient" and entry.entity_id:
        ing = (
            db.query(IngredientModel)
            .filter(IngredientModel.ingredient_id == entry.entity_id)
            .first()
        )
        if not ing:
            raise ValueError("Ingredient no longer exists")
        if "stock" in before:
            ing.stock = float(before["stock"])
    elif entry.entity_type == "purchase_order" and entry.entity_id:
        po = (
            db.query(PurchaseOrderModel)
            .filter(PurchaseOrderModel.purchase_order_id == entry.entity_id)
            .first()
        )
        if not po:
            raise ValueError("Purchase order no longer exists")
        if entry.action == "draft" and po.status == "draft":
            db.delete(po)
        elif "status" in before:
            po.status = before["status"]
    else:
        raise ValueError(f"Undo is not supported for {entry.entity_type}/{entry.action}")

    entry.undone = True
    record_audit_log(
        db,
        actor=actor,
        agent_name="Supervisor",
        tool_name="undo_audit_log",
        entity_type=entry.entity_type,
        entity_id=entry.entity_id,
        action="undo",
        summary=f"Undid: {entry.summary}",
    )
    db.commit()
    return {"ok": True, "undone_log_id": log_id, "summary": entry.summary}


# ---------------------------------------------------------------------------
# Kitchen Operations
# ---------------------------------------------------------------------------

def get_kitchen_load(db: Session) -> dict[str, Any]:
    active = (
        db.query(OrderModel)
        .filter(OrderModel.status.notin_(("cancelled", "picked_up", "completed", "no_show")))
        .all()
    )
    active_sorted = sorted(active, key=lambda o: (o.eta_minutes or 999, o.created_at or ""))
    total_eta = sum(o.eta_minutes or 0 for o in active)
    busy = len(active) >= 8
    suggested_bump = 10 if len(active) >= 10 else (5 if len(active) >= 6 else 0)
    return {
        "active_orders": len(active),
        "total_estimated_minutes": total_eta,
        "average_eta_minutes": round(total_eta / len(active), 1) if active else 0,
        "kitchen_busy": busy,
        "suggested_eta_bump_minutes": suggested_bump,
        "order_ids": [o.order_id for o in active_sorted],
        "orders": [
            {
                "order_id": o.order_id,
                "customer_name": o.customer_name,
                "status": o.status,
                "eta_minutes": o.eta_minutes,
                "order_type": o.order_type,
                "pickup_code": o.pickup_code,
                "scheduled_for": o.scheduled_for,
                "total": o.total,
            }
            for o in active_sorted
        ],
        "by_status": dict(Counter(o.status for o in active)),
    }


def bulk_update_orders(
    db: Session,
    *,
    order_ids: list[str] | None = None,
    eta_delta: int | None = None,
    eta_minutes: int | None = None,
    status: str | None = None,
    actor: str = "admin",
    agent_name: str = "Kitchen Ops",
) -> dict[str, Any]:
    query = db.query(OrderModel).filter(
        OrderModel.status.notin_(("cancelled", "picked_up", "completed", "no_show"))
    )
    if order_ids:
        query = query.filter(OrderModel.order_id.in_(order_ids))
    orders = query.all()
    updated: list[str] = []
    allowed = {
        "scheduled": {"due_soon", "accepted", "preparing", "cancelled", "no_show"},
        "due_soon": {"accepted", "preparing", "cancelled", "no_show"},
        "placed": {"accepted", "preparing", "cancelled"},
        "accepted": {"preparing", "cancelled"},
        "preparing": {"ready", "ready_for_pickup", "cancelled"},
        "ready": {"completed", "picked_up", "no_show"},
        "ready_for_pickup": {"picked_up", "completed", "no_show", "cancelled"},
    }
    for order in orders:
        before = {"status": order.status, "eta_minutes": order.eta_minutes}
        changed = False
        if eta_delta is not None:
            order.eta_minutes = max(5, (order.eta_minutes or 15) + eta_delta)
            changed = True
        elif eta_minutes is not None:
            order.eta_minutes = max(5, eta_minutes)
            changed = True
        if status and status != order.status and status in allowed.get(order.status, set()):
            order.status = status
            history = list(order.status_history or [])
            history.append({"status": status, "timestamp": _now_iso()})
            order.status_history = history
            changed = True
        if changed:
            updated.append(order.order_id)
            record_audit_log(
                db,
                actor=actor,
                agent_name=agent_name,
                tool_name="bulk_update_orders",
                entity_type="order",
                entity_id=order.order_id,
                action="update",
                summary=f"Updated order {order.order_id} (status={order.status}, eta={order.eta_minutes}m)",
                before_state=before,
                after_state={"status": order.status, "eta_minutes": order.eta_minutes},
            )
    db.commit()
    return {"updated_count": len(updated), "updated_order_ids": updated}


# ---------------------------------------------------------------------------
# Menu & Availability
# ---------------------------------------------------------------------------

def toggle_item_availability(
    db: Session,
    *,
    item_id: str,
    available: bool,
    reason: str | None = None,
    actor: str = "admin",
    agent_name: str = "Menu & Pricing",
) -> dict[str, Any]:
    item = db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first()
    if item is None:
        raise ValueError(f"Menu item '{item_id}' not found")
    before = {"available": item.available}
    item.available = available
    affected_deals = []
    for deal in db.query(MenuItemModel).filter(MenuItemModel.type == "deal").all():
        for slot in deal.slots or []:
            options = slot.get("options") or []
            if item_id in options:
                affected_deals.append(deal.id)
                break
    record_audit_log(
        db,
        actor=actor,
        agent_name=agent_name,
        tool_name="toggle_item_availability",
        entity_type="menu_item",
        entity_id=item.id,
        action="availability",
        summary=f"Set '{item.name}' to {'available' if available else 'sold out'}"
        + (f" ({reason})" if reason else ""),
        before_state=before,
        after_state={"available": available},
    )
    db.commit()
    return {
        "item_id": item.id,
        "name": item.name,
        "available": item.available,
        "affected_deals": affected_deals,
    }


def update_menu_item_tool(
    db: Session,
    *,
    item_id: str,
    updates: dict[str, Any],
    actor: str = "admin",
    agent_name: str = "Menu & Pricing",
) -> dict[str, Any]:
    item = db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first()
    if item is None:
        raise ValueError(f"Menu item '{item_id}' not found")
    allowed = ("price", "available", "prep_time_minutes", "aliases", "tags", "allergens")
    before = {k: getattr(item, k) for k in allowed if k in updates}
    for key in allowed:
        if key in updates and updates[key] is not None:
            setattr(item, key, updates[key])
    after = {k: getattr(item, k) for k in allowed if k in updates}
    record_audit_log(
        db,
        actor=actor,
        agent_name=agent_name,
        tool_name="update_menu_item",
        entity_type="menu_item",
        entity_id=item.id,
        action="update",
        summary=f"Updated '{item.name}' ({', '.join(after.keys())})",
        before_state=before,
        after_state=after,
    )
    db.commit()
    return {"item_id": item.id, "name": item.name, "updated": after}


# ---------------------------------------------------------------------------
# Inventory & Purchasing
# ---------------------------------------------------------------------------

def forecast_low_stock(db: Session) -> dict[str, Any]:
    ingredients = db.query(IngredientModel).order_by(IngredientModel.name.asc()).all()
    txns = db.query(InventoryTransactionModel).filter(
        InventoryTransactionModel.action == "order_deduction"
    ).all()
    usage_map: dict[str, float] = {}
    for txn in txns:
        usage_map[txn.ingredient_id] = usage_map.get(txn.ingredient_id, 0.0) + txn.qty

    low_items = []
    expired_items = []
    healthy_items = []
    for ing in ingredients:
        expired = _is_expired(ing.expiry_date)
        usage = round(usage_map.get(ing.ingredient_id, 0.0), 2)
        suggested_qty = max(5.0, round(max(0.0, ing.low_threshold * 2 - ing.stock) + usage, 1))
        payload = {
            "ingredient_id": ing.ingredient_id,
            "name": ing.name,
            "unit": ing.unit,
            "stock": ing.stock,
            "low_threshold": ing.low_threshold,
            "expiry_date": ing.expiry_date,
            "supplier": ing.supplier,
            "recent_usage": usage,
            "suggested_order_qty": suggested_qty,
            "expired": expired,
        }
        if expired:
            expired_items.append(payload)
        elif ing.stock <= ing.low_threshold:
            low_items.append(payload)
        else:
            healthy_items.append(payload)

    return {
        "low_stock": low_items,
        "expired": expired_items,
        "healthy_count": len(healthy_items),
        "total_ingredients": len(ingredients),
    }


def draft_purchase_order_tool(
    db: Session,
    *,
    ingredient_id: str | None = None,
    items: list[dict[str, Any]] | None = None,
    actor: str = "admin",
    agent_name: str = "Inventory & Purchasing",
) -> dict[str, Any]:
    if items:
        po = PurchaseOrderModel(
            purchase_order_id=f"po_{uuid4().hex[:10]}",
            status="draft",
            created_by="agent",
            items=items,
            requires_admin_approval=True,
        )
        db.add(po)
        db.flush()
    else:
        po = ops_draft_purchase_order(db, ingredient_id=ingredient_id)
        if not po.items and ingredient_id:
            ing = (
                db.query(IngredientModel)
                .filter(IngredientModel.ingredient_id == ingredient_id)
                .first()
            )
            if ing:
                qty = max(5.0, round(ing.low_threshold * 2 - ing.stock, 1))
                po.items = [
                    {
                        "ingredient_id": ing.ingredient_id,
                        "name": ing.name,
                        "qty": qty,
                        "unit": ing.unit,
                        "supplier": ing.supplier or "Default Supplier",
                        "reason": "needed before publishing combo deal / restocking",
                    }
                ]
        if not po.items:
            db.rollback()
            raise ValueError(
                "All ingredients are sufficiently stocked — no low-stock items require a purchase order right now."
            )
    record_audit_log(
        db,
        actor=actor,
        agent_name=agent_name,
        tool_name="draft_purchase_order",
        entity_type="purchase_order",
        entity_id=po.purchase_order_id,
        action="draft",
        summary=f"Drafted purchase order {po.purchase_order_id} ({len(po.items or [])} item(s))",
        before_state={},
        after_state={"status": po.status, "items": po.items or []},
    )
    db.commit()
    db.refresh(po)
    return {
        "purchase_order_id": po.purchase_order_id,
        "status": po.status,
        "created_by": po.created_by,
        "items": po.items or [],
        "requires_admin_approval": po.requires_admin_approval,
    }


def log_stock_adjustment(
    db: Session,
    *,
    ingredient_id: str,
    action: str,
    qty: float,
    actor: str = "admin",
    agent_name: str = "Inventory & Purchasing",
) -> dict[str, Any]:
    ing = (
        db.query(IngredientModel)
        .filter(IngredientModel.ingredient_id == ingredient_id)
        .first()
    )
    if ing is None:
        raise ValueError(f"Ingredient '{ingredient_id}' not found")
    before = {"stock": ing.stock}
    adjust_inventory(ing, action=action, qty=qty, db=db)
    record_audit_log(
        db,
        actor=actor,
        agent_name=agent_name,
        tool_name="log_stock_adjustment",
        entity_type="ingredient",
        entity_id=ing.ingredient_id,
        action=action,
        summary=f"Adjusted '{ing.name}' ({action} {qty} {ing.unit}) -> {ing.stock} {ing.unit}",
        before_state=before,
        after_state={"stock": ing.stock},
    )
    db.commit()
    db.refresh(ing)
    return {
        "ingredient_id": ing.ingredient_id,
        "name": ing.name,
        "action": action,
        "qty": qty,
        "stock": ing.stock,
        "unit": ing.unit,
    }


# ---------------------------------------------------------------------------
# Analytics, QA & Self-Healing
# ---------------------------------------------------------------------------

def run_sales_analytics(db: Session, metric: str | None = None) -> dict[str, Any]:
    orders = db.query(OrderModel).all()
    counts: Counter[str] = Counter()
    hours: Counter[int] = Counter()
    combos: Counter[tuple[str, ...]] = Counter()
    for order in orders:
        if order.status == "cancelled":
            continue
        ids: list[str] = []
        for line in order.items:
            counts[line.item_id] += line.qty
            ids.extend([line.item_id] * line.qty)
        if len(ids) > 1:
            combos[tuple(sorted(ids))] += 1
        try:
            hours[datetime.fromisoformat(order.created_at).hour] += 1
        except (TypeError, ValueError):
            pass

    menu_items = db.query(MenuItemModel).all()
    deals = {m.id for m in menu_items if m.type == "deal"}
    valid = [o for o in orders if o.status != "cancelled"]
    revenue = sum(o.total for o in valid)
    aov = round(revenue / len(valid)) if valid else 0
    top_dishes = [{"item_id": k, "orders": v} for k, v in counts.most_common(5)]
    if not top_dishes:
        top_dishes = [
            {"item_id": row.id, "orders": 0}
            for row in menu_items
            if row.type != "deal"
        ][:2]

    slow_dishes = sorted(
        [
            {"item_id": m.id, "name": m.name, "orders": counts.get(m.id, 0), "price": m.price}
            for m in menu_items
            if m.type != "deal" and m.available
        ],
        key=lambda x: (x["orders"], x["price"]),
    )[:5]

    return {
        "total_orders": len(orders),
        "valid_orders": len(valid),
        "revenue": revenue,
        "average_order_value": aov,
        "cancellations": sum(o.status == "cancelled" for o in orders),
        "top_dishes": top_dishes,
        "slow_dishes": slow_dishes,
        "peak_hours": [{"hour": k, "orders": v} for k, v in hours.most_common(5)],
        "deal_performance": [
            {"item_id": k, "orders": counts[k]}
            for k in sorted(deals, key=lambda x: (-counts[x], x))
        ],
        "popular_combos": [
            {"items": list(k), "orders": v} for k, v in combos.most_common(5)
        ],
        "requested_metric": metric,
    }


def summarize_agent_failures(db: Session) -> dict[str, Any]:
    failed = db.query(AgentTraceModel).filter(AgentTraceModel.passed.is_(False)).all()
    counts: Counter[str] = Counter()
    samples = []
    for trace in failed:
        cat = (trace.evaluation or {}).get("failure_category") or "unresolved"
        counts[cat] += 1
        if len(samples) < 5:
            samples.append(
                {
                    "trace_id": trace.id,
                    "session_id": trace.session_id,
                    "category": cat,
                    "user_message": trace.user_message,
                    "agent_reply": trace.agent_reply,
                    "timestamp": trace.timestamp,
                }
            )
    return {
        "total_failed": len(failed),
        "by_category": dict(counts),
        "recent_samples": samples,
    }


def suggest_missing_aliases(db: Session) -> list[dict[str, Any]]:
    failed = db.query(AgentTraceModel).filter(AgentTraceModel.passed.is_(False)).all()
    menu_items = db.query(MenuItemModel).all()
    suggestions: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for trace in failed:
        text = (trace.user_message or "").strip()
        if not text:
            continue
        words = [w for w in re.findall(r"[a-zA-Z]{3,}", text.lower()) if w not in ("want", "need", "give", "please", "order", "with", "have", "one", "two", "for")]
        for item in menu_items:
            name_tokens = set(re.findall(r"[a-zA-Z]{3,}", item.name.lower()))
            existing_aliases = {a.lower() for a in (item.aliases or [])}
            overlap = [w for w in words if w in name_tokens]
            if overlap:
                candidate = " ".join(words[:3]).strip()
                if candidate and candidate != item.name.lower() and candidate not in existing_aliases:
                    key = (item.id, candidate)
                    if key not in seen:
                        seen.add(key)
                        suggestions.append(
                            {
                                "item_id": item.id,
                                "item_name": item.name,
                                "suggested_alias": candidate,
                                "source_message": text,
                                "trace_id": trace.id,
                            }
                        )
                break
    return suggestions[:10]


def summarize_handoff(db: Session, handoff_id: str) -> dict[str, Any]:
    handoff = db.query(HandoffModel).filter(HandoffModel.handoff_id == handoff_id).first()
    if handoff is None:
        raise ValueError(f"Handoff '{handoff_id}' not found")
    transcript = handoff.transcript or []
    cart = handoff.cart or {}
    return {
        "handoff_id": handoff.handoff_id,
        "status": handoff.status,
        "reason": handoff.reason,
        "message_count": len(transcript),
        "cart_total": cart.get("total", 0),
        "summary": f"Case {handoff.handoff_id} ({handoff.reason}): {len(transcript)} messages, cart Rs. {cart.get('total', 0)}.",
        "recommended_reply": "Staff ne aap ki request dekh li hai — hum order continue kar rahe hain.",
    }


def search_orders_or_reservations(db: Session, query: str) -> dict[str, Any]:
    q = query.strip().lower()
    orders = db.query(OrderModel).all()
    matched_orders = [
        {
            "order_id": o.order_id,
            "customer_name": o.customer_name,
            "pickup_code": o.pickup_code,
            "status": o.status,
            "total": o.total,
        }
        for o in orders
        if q in (o.order_id or "").lower()
        or q in (o.customer_name or "").lower()
        or q in (o.pickup_code or "").lower()
        or q in (o.status or "").lower()
    ][:10]
    reservations = db.query(ReservationModel).all()
    matched_res = [
        {
            "reservation_id": r.reservation_id,
            "name": r.name,
            "date": r.date,
            "time": r.time,
            "party_size": r.party_size,
            "status": r.status,
        }
        for r in reservations
        if q in (r.reservation_id or "").lower()
        or q in (r.name or "").lower()
        or q in (r.status or "").lower()
    ][:10]
    return {"query": query, "orders": matched_orders, "reservations": matched_res}


def generate_daily_briefing(db: Session) -> dict[str, Any]:
    analytics = run_sales_analytics(db)
    kitchen = get_kitchen_load(db)
    inventory = forecast_low_stock(db)
    failures = summarize_agent_failures(db)
    pending_handoffs = (
        db.query(HandoffModel).filter(HandoffModel.status == "pending").count()
    )
    draft_pos = (
        db.query(PurchaseOrderModel).filter(PurchaseOrderModel.status == "draft").count()
    )
    feedback = db.query(FeedbackModel).all()
    avg_rating = (
        round(sum(f.rating for f in feedback) / len(feedback), 1) if feedback else 0
    )
    highlights = [
        f"Revenue: Rs. {analytics['revenue']:,} across {analytics['valid_orders']} active/completed orders (AOV Rs. {analytics['average_order_value']:,}).",
        f"Kitchen load: {kitchen['active_orders']} active order(s)"
        + (f" — busy! Suggest +{kitchen['suggested_eta_bump_minutes']}m ETA." if kitchen["kitchen_busy"] else " (normal)."),
    ]
    warnings = []
    if inventory["low_stock"]:
        warnings.append(f"{len(inventory['low_stock'])} ingredient(s) are low on stock.")
    if inventory["expired"]:
        warnings.append(f"{len(inventory['expired'])} ingredient(s) are expired.")
    if pending_handoffs:
        warnings.append(f"{pending_handoffs} customer handoff(s) waiting for staff.")
    if draft_pos:
        warnings.append(f"{draft_pos} draft purchase order(s) need approval.")
    if failures["total_failed"]:
        warnings.append(f"{failures['total_failed']} failed AI conversation trace(s) logged.")

    return {
        "date": datetime.now(timezone.utc).date().isoformat(),
        "revenue": analytics["revenue"],
        "average_order_value": analytics["average_order_value"],
        "active_orders": kitchen["active_orders"],
        "feedback_average": avg_rating,
        "pending_approvals": pending_handoffs + draft_pos,
        "pending_handoffs": pending_handoffs,
        "draft_purchase_orders": draft_pos,
        "low_stock_count": len(inventory["low_stock"]),
        "expired_count": len(inventory["expired"]),
        "failed_traces_count": failures["total_failed"],
        "highlights": highlights,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Section 4.1: AI Revenue Booster & Combo Deal Generator
# ---------------------------------------------------------------------------

def diagnose_revenue(db: Session) -> dict[str, Any]:
    analytics = run_sales_analytics(db)
    reasons = []
    if analytics["valid_orders"] == 0:
        reasons.append("No completed orders recorded yet.")
    elif analytics["average_order_value"] < 1200:
        reasons.append(
            f"Average order value is Rs. {analytics['average_order_value']:,} — bundling sides/drinks can lift it."
        )
    if analytics["cancellations"] > 0:
        reasons.append(f"{analytics['cancellations']} cancelled order(s) reduced revenue.")
    if analytics["slow_dishes"]:
        slow_names = ", ".join(d["name"] for d in analytics["slow_dishes"][:2])
        reasons.append(f"Slow-moving dishes that can be bundled: {slow_names}.")
    return {
        "revenue": analytics["revenue"],
        "valid_orders": analytics["valid_orders"],
        "average_order_value": analytics["average_order_value"],
        "cancellations": analytics["cancellations"],
        "reasons": reasons or ["Sales are steady; combo bundles can still boost average order value."],
    }


def find_combo_opportunities(db: Session) -> dict[str, Any]:
    """Identify appetizing main-dish + side/drink combo pairs that lift revenue and AOV."""
    analytics = run_sales_analytics(db)
    inventory = forecast_low_stock(db)
    menu_items = [
        m for m in db.query(MenuItemModel).all() if m.type != "deal" and m.available
    ]
    menu_by_id = {m.id: m for m in menu_items}
    order_counts = {d["item_id"]: d["orders"] for d in analytics["top_dishes"]}

    # Prefer a hearty main dish (never just naan/raita/drink) as the anchor of a feast combo
    side_cats = {"bread", "sides", "drinks", "beverages", "extras", "dessert", "desserts"}
    mains = [
        m for m in menu_items
        if (m.category or "").lower() not in side_cats and m.price >= 300
    ]
    mains.sort(key=lambda m: (order_counts.get(m.id, 0) * m.price, order_counts.get(m.id, 0), m.price), reverse=True)

    sides_and_drinks = [
        m for m in menu_items
        if (m.category or "").lower() in side_cats or m.price < 300
    ]
    sides_and_drinks.sort(key=lambda m: (order_counts.get(m.id, 0), -m.price))

    candidate_ids: list[str] = []
    if mains:
        candidate_ids.append(mains[0].id)
        # Add a second popular/profitable main or side for a real feast bundle
        if len(mains) > 1 and mains[0].price < 1000:
            candidate_ids.append(mains[1].id)
    if sides_and_drinks:
        for s in sides_and_drinks:
            if s.id not in candidate_ids:
                candidate_ids.append(s.id)
                break
    # Ensure at least 2 items
    if len(candidate_ids) < 2:
        for m in menu_items:
            if m.id not in candidate_ids:
                candidate_ids.append(m.id)
            if len(candidate_ids) >= 2:
                break

    return {
        "recommended_item_ids": candidate_ids,
        "top_dishes": analytics["top_dishes"][:3],
        "slow_dishes": analytics["slow_dishes"][:3],
        "popular_combos": analytics["popular_combos"][:3],
        "low_stock_ingredients": inventory["low_stock"],
        "expired_ingredients": inventory["expired"],
    }


def check_deal_stock_readiness(db: Session, item_ids: list[str]) -> dict[str, Any]:
    blockers: list[dict[str, Any]] = []
    swap_candidates: list[dict[str, Any]] = []

    for item_id in item_ids:
        item = db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first()
        if item is None:
            blockers.append(
                {
                    "type": "missing_item",
                    "item_id": item_id,
                    "message": f"Menu item '{item_id}' does not exist.",
                }
            )
            continue
        if not item.available:
            blockers.append(
                {
                    "type": "sold_out_item",
                    "item_id": item.id,
                    "item_name": item.name,
                    "message": f"'{item.name}' is currently marked sold out.",
                }
            )

        recipes = db.query(RecipeModel).filter(RecipeModel.item_id == item.id).all()
        for recipe in recipes:
            ing = (
                db.query(IngredientModel)
                .filter(IngredientModel.ingredient_id == recipe.ingredient_id)
                .first()
            )
            if ing is None:
                blockers.append(
                    {
                        "type": "missing_ingredient",
                        "item_id": item.id,
                        "item_name": item.name,
                        "ingredient_id": recipe.ingredient_id,
                        "message": f"Recipe ingredient '{recipe.ingredient_id}' for {item.name} does not exist.",
                    }
                )
                continue
            if _is_expired(ing.expiry_date):
                blockers.append(
                    {
                        "type": "expired_ingredient",
                        "item_id": item.id,
                        "item_name": item.name,
                        "ingredient_id": ing.ingredient_id,
                        "ingredient_name": ing.name,
                        "unit": ing.unit,
                        "stock": ing.stock,
                        "low_threshold": ing.low_threshold,
                        "message": f"'{ing.name}' (used in {item.name}) is expired ({ing.expiry_date}).",
                    }
                )
            elif ing.stock <= 0:
                blockers.append(
                    {
                        "type": "out_of_stock",
                        "item_id": item.id,
                        "item_name": item.name,
                        "ingredient_id": ing.ingredient_id,
                        "ingredient_name": ing.name,
                        "unit": ing.unit,
                        "stock": ing.stock,
                        "low_threshold": ing.low_threshold,
                        "suggested_add_qty": max(10.0, ing.low_threshold * 2),
                        "message": f"'{ing.name}' (used in {item.name}) is finished (0 {ing.unit}).",
                    }
                )
            elif ing.stock <= ing.low_threshold:
                blockers.append(
                    {
                        "type": "low_stock",
                        "item_id": item.id,
                        "item_name": item.name,
                        "ingredient_id": ing.ingredient_id,
                        "ingredient_name": ing.name,
                        "unit": ing.unit,
                        "stock": ing.stock,
                        "low_threshold": ing.low_threshold,
                        "suggested_add_qty": max(
                            5.0, round(ing.low_threshold * 2 - ing.stock, 1)
                        ),
                        "message": f"'{ing.name}' (used in {item.name}) is low ({ing.stock} {ing.unit} left, threshold {ing.low_threshold} {ing.unit}).",
                    }
                )

    if blockers:
        blocked_item_ids = {b.get("item_id") for b in blockers}
        for m in db.query(MenuItemModel).filter(MenuItemModel.type != "deal", MenuItemModel.available.is_(True)).all():
            if m.id in blocked_item_ids or m.id in item_ids:
                continue
            recipes = db.query(RecipeModel).filter(RecipeModel.item_id == m.id).all()
            ok = True
            for r in recipes:
                ing = db.query(IngredientModel).filter(IngredientModel.ingredient_id == r.ingredient_id).first()
                if ing and (_is_expired(ing.expiry_date) or ing.stock <= ing.low_threshold):
                    ok = False
                    break
            if ok:
                swap_candidates.append({"item_id": m.id, "name": m.name, "price": m.price})

    return {
        "ready": len(blockers) == 0,
        "blockers": blockers,
        "swap_candidates": swap_candidates[:4],
    }


def propose_combo_deal(
    db: Session,
    *,
    item_ids: list[str] | None = None,
    target_discount_pct: int = 12,
    name: str | None = None,
) -> dict[str, Any]:
    analytics = run_sales_analytics(db)
    if not item_ids:
        opp = find_combo_opportunities(db)
        item_ids = opp["recommended_item_ids"]

    items = [
        db.query(MenuItemModel).filter(MenuItemModel.id == iid).first()
        for iid in item_ids
    ]
    valid_items = [i for i in items if i is not None]
    if not valid_items:
        return {"ready": False, "error": "No valid menu items found to build a combo deal."}

    normal_price = sum(i.price for i in valid_items)
    discount_pct = max(5, min(40, int(target_discount_pct)))
    deal_price = max(1, int(round(normal_price * (1 - discount_pct / 100.0) / 10.0) * 10))
    savings = max(0, normal_price - deal_price)
    aov = analytics["average_order_value"]
    aov_lift = deal_price - aov if aov > 0 else 0

    deal_name = name or (
        f"{valid_items[0].name.split()[0]} Feast Combo"
        if valid_items
        else "Revenue Booster Combo"
    )
    readiness = check_deal_stock_readiness(db, [i.id for i in valid_items])

    return {
        "id": f"deal_{_slugify(deal_name)}_{uuid4().hex[:4]}",
        "name": deal_name,
        "category": "deals",
        "item_ids": [i.id for i in valid_items],
        "items": [{"id": i.id, "name": i.name, "price": i.price} for i in valid_items],
        "normal_price": normal_price,
        "deal_price": deal_price,
        "savings": savings,
        "discount_pct": round((savings / normal_price) * 100) if normal_price else discount_pct,
        "current_aov": aov,
        "projected_aov_lift": aov_lift,
        "slots": [
            {
                "name": f"slot_{idx + 1}",
                "label": i.name,
                "options": [i.id],
                "qty": 1,
            }
            for idx, i in enumerate(valid_items)
        ],
        "prep_time_minutes": max(i.prep_time_minutes for i in valid_items),
        "stock_readiness": readiness,
        "ready_to_publish": readiness["ready"],
        "reason": (
            f"Combines { ' + '.join(i.name for i in valid_items) } with Rs. {savings} savings "
            f"to increase average order value."
        ),
    }


def propose_multiple_combo_deals(
    db: Session,
    *,
    target_discount_pct: int = 12,
) -> list[dict[str, Any]]:
    """Propose 2-3 distinct combo deal strategies so the admin can choose which one to publish:
    1. Best-Seller Booster (high-demand main + popular side/drink)
    2. Slow-Item Mover (popular main + less-ordered item to boost slow sales)
    3. Family AOV Feast (two strong mains + drink for higher ticket size)
    """
    analytics = run_sales_analytics(db)
    menu_items = [
        m for m in db.query(MenuItemModel).all() if m.type != "deal" and m.available
    ]
    if len(menu_items) < 2:
        return [propose_combo_deal(db, target_discount_pct=target_discount_pct)]

    order_counts = {d["item_id"]: d["orders"] for d in analytics["top_dishes"]}
    side_cats = {"bread", "sides", "drinks", "beverages", "extras", "dessert", "desserts"}
    mains = [
        m for m in menu_items
        if (m.category or "").lower() not in side_cats and m.price >= 300
    ]
    mains.sort(key=lambda m: (order_counts.get(m.id, 0) * m.price, order_counts.get(m.id, 0), m.price), reverse=True)
    sides = [
        m for m in menu_items
        if (m.category or "").lower() in side_cats or m.price < 300
    ]
    # Most popular sides first vs slowest items first
    popular_sides = sorted(sides, key=lambda m: (order_counts.get(m.id, 0), m.price), reverse=True)
    slow_items = sorted(menu_items, key=lambda m: (order_counts.get(m.id, 0), m.price))

    proposals: list[dict[str, Any]] = []
    seen_sets: set[tuple[str, ...]] = set()

    def _add(strategy: str, name: str, ids: list[str], discount: int, note: str) -> None:
        unique_ids = list(dict.fromkeys(ids))
        if len(unique_ids) < 2:
            return
        key = tuple(sorted(unique_ids))
        if key in seen_sets:
            return
        seen_sets.add(key)
        p = propose_combo_deal(
            db,
            item_ids=unique_ids,
            target_discount_pct=discount,
            name=name,
        )
        if "error" not in p:
            p["strategy"] = strategy
            p["reason"] = note
            proposals.append(p)

    # Option 1: Best-Seller Booster
    if mains and popular_sides:
        _add(
            "Best-Seller Booster",
            f"{mains[0].name.split()[0]} Popular Combo",
            [mains[0].id, popular_sides[0].id],
            target_discount_pct,
            "Pairs your highest-revenue dish with a popular side/drink for quick repeat sales.",
        )

    # Option 2: Slow-Item Mover
    if mains:
        slow_pick = next((x for x in slow_items if x.id != mains[0].id), None)
        if slow_pick:
            _add(
                "Slow-Item Mover",
                f"{mains[0].name.split()[0]} Discovery Combo",
                [mains[0].id, slow_pick.id],
                min(20, target_discount_pct + 3),
                f"Bundles popular {mains[0].name} with slower-moving {slow_pick.name} to lift less-ordered sales.",
            )

    # Option 3: Family AOV Feast
    if len(mains) >= 2:
        ids = [mains[0].id, mains[1].id]
        if popular_sides and popular_sides[0].id not in ids:
            ids.append(popular_sides[0].id)
        _add(
            "Family AOV Feast",
            "Dastarkhwan Family Feast",
            ids,
            min(18, target_discount_pct + 2),
            "Bundles two top main dishes to raise average order value per table/checkout.",
        )

    if not proposals:
        fallback = propose_combo_deal(db, target_discount_pct=target_discount_pct)
        fallback["strategy"] = "Best-Seller Booster"
        proposals.append(fallback)
    return proposals


def publish_deal(
    db: Session,
    *,
    deal_payload: dict[str, Any],
    actor: str = "admin",
    agent_name: str = "Revenue Booster",
) -> dict[str, Any]:
    if not isinstance(deal_payload, dict):
        raise ValueError("Deal payload must be an object")
    item_ids = deal_payload.get("item_ids")
    if not isinstance(item_ids, list) or not item_ids or any(not isinstance(i, str) or not i for i in item_ids):
        raise ValueError("Deal must include at least one valid item_id")

    items = [db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first() for item_id in item_ids]
    if any(item is None or item.type == "deal" for item in items):
        raise ValueError("Deal items must reference existing non-deal menu items")
    normal_price = sum(item.price for item in items)
    try:
        proposed_normal_price = int(deal_payload.get("normal_price", normal_price))
    except (TypeError, ValueError):
        raise ValueError("Deal normal price must match the authoritative menu total") from None
    if proposed_normal_price != normal_price:
        raise ValueError("Deal normal price must match the authoritative menu total")
    if "discount_pct" not in deal_payload and "savings" not in deal_payload:
        raise ValueError("Deal payload must include its proposed savings or discount")
    try:
        price = int(deal_payload.get("deal_price", deal_payload.get("price")))
    except (TypeError, ValueError):
        raise ValueError("Deal price must be a positive integer") from None
    if price <= 0 or price > normal_price:
        raise ValueError("Deal price must be positive and no greater than the authoritative menu total")
    if "savings" in deal_payload:
        try:
            savings = int(deal_payload["savings"])
        except (TypeError, ValueError):
            raise ValueError("Deal savings must match the authoritative prices") from None
        if savings != normal_price - price:
            raise ValueError("Deal price does not match the proposed savings")
    if "discount_pct" in deal_payload:
        try:
            discount_pct = int(deal_payload["discount_pct"])
        except (TypeError, ValueError):
            raise ValueError("Deal discount must match the authoritative price") from None
        expected_price = max(1, int(round(normal_price * (1 - discount_pct / 100.0) / 10.0) * 10))
        if not 5 <= discount_pct <= 40 or price != expected_price:
            raise ValueError("Deal price does not match the proposed discount")

    slots = deal_payload.get("slots")
    if slots is not None:
        if not isinstance(slots, list) or not slots:
            raise ValueError("Deal slots must be a non-empty list")
        slot_item_ids = []
        for slot in slots:
            if not isinstance(slot, dict) or not isinstance(slot.get("options"), list) or not slot["options"]:
                raise ValueError("Each deal slot must have menu item options")
            try:
                qty = int(slot.get("qty", 1))
            except (TypeError, ValueError):
                raise ValueError("Deal slot quantity must be a positive integer") from None
            if qty <= 0 or any(option not in item_ids for option in slot["options"]):
                raise ValueError("Deal slots must use listed deal items with positive quantities")
            for option in slot["options"]:
                slot_item_ids.extend([option] * qty)
        if sorted(slot_item_ids) != sorted(item_ids):
            raise ValueError("Deal slots must match the listed deal items and quantities")

    readiness = check_deal_stock_readiness(db, item_ids)
    if not readiness["ready"]:
        raise ValueError(
            "Cannot publish deal until stock issues are resolved: "
            + "; ".join(b["message"] for b in readiness["blockers"])
        )

    deal_id = _slugify(deal_payload.get("id") or deal_payload.get("name") or f"deal_{uuid4().hex[:6]}")
    if db.query(MenuItemModel).filter(MenuItemModel.id == deal_id).first():
        deal_id = f"{deal_id}_{uuid4().hex[:4]}"

    deal = MenuItemModel(
        id=deal_id,
        name=str(deal_payload.get("name") or "Combo Deal").strip(),
        price=price,
        category=str(deal_payload.get("category") or "deals"),
        available=True,
        allergens=[],
        modifiers=[],
        type="deal",
        aliases=[str(deal_payload.get("name") or "").lower()],
        tags=["combo", "revenue_booster", "ai_generated"],
        prep_time_minutes=int(deal_payload.get("prep_time_minutes") or 20),
        slots=deal_payload.get("slots") or [{"name": "items", "options": item_ids}],
    )
    db.add(deal)
    record_audit_log(
        db,
        actor=actor,
        agent_name=agent_name,
        tool_name="publish_deal",
        entity_type="menu_item",
        entity_id=deal.id,
        action="create_deal",
        summary=f"Published combo deal '{deal.name}' at Rs. {deal.price}",
        before_state={},
        after_state={"id": deal.id, "name": deal.name, "price": deal.price, "type": "deal"},
    )
    db.commit()
    db.refresh(deal)
    return {
        "id": deal.id,
        "name": deal.name,
        "price": deal.price,
        "type": deal.type,
        "available": deal.available,
        "slots": deal.slots or [],
    }


def track_deal_performance(db: Session, deal_id: str) -> dict[str, Any]:
    deal = db.query(MenuItemModel).filter(MenuItemModel.id == deal_id).first()
    if deal is None:
        raise ValueError(f"Deal '{deal_id}' not found")
    orders = db.query(OrderModel).filter(OrderModel.status != "cancelled").all()
    units_sold = 0
    revenue = 0
    for order in orders:
        for line in order.items:
            if line.item_id == deal_id:
                units_sold += line.qty
                revenue += line.line_total
    return {
        "deal_id": deal.id,
        "name": deal.name,
        "price": deal.price,
        "units_sold": units_sold,
        "revenue_generated": revenue,
        "status": "performing" if units_sold >= 3 else ("early" if units_sold > 0 else "no_sales_yet"),
    }

from sqlalchemy.orm import Session
from app.models import OrderModel

def get_order_status(order_id: str, db: Session) -> dict:
    """
    Retrieves order details and current status by order_id.
    """
    order = db.query(OrderModel).filter(OrderModel.order_id == order_id).first()
    if not order:
        return {"error": "Order not found", "order_id": order_id}, 404

    items = []
    for line in order.items:
        items.append({
            "item_id": line.item_id,
            "name": line.name,
            "qty": line.qty,
            "modifiers": line.modifiers or {},
            "selections": line.selections or {},
            "person_label": line.person_label,
            "unit_price": line.unit_price,
            "line_total": line.line_total
        })

    can_cancel = order.status in ("placed", "accepted")
    can_change = order.status in ("placed", "accepted")

    return {
        "order_id": order.order_id,
        "status": order.status,
        "eta_minutes": order.eta_minutes,
        "can_cancel": can_cancel,
        "can_change": can_change,
        "scheduled_for": order.scheduled_for,
        "items": items,
        "subtotal": order.subtotal,
        "tax": order.tax,
        "total": order.total
    }, 200

def cancel_order(order_id: str, db: Session) -> dict:
    """
    Cancels an order if its status is 'placed' or 'accepted'.
    """
    order = db.query(OrderModel).filter(OrderModel.order_id == order_id).first()
    if not order:
        return {"error": "Order not found", "order_id": order_id}, 404

    if order.status not in ("placed", "accepted"):
        return {
            "error": f"Order cannot be cancelled in status '{order.status}'.",
            "order_id": order.order_id,
            "status": order.status,
            "can_cancel": False,
            "can_change": False
        }, 400

    order.status = "cancelled"
    order.can_cancel = False
    order.can_change = False

    # Append to status history
    history = order.status_history or []
    history.append({"status": "cancelled", "timestamp": "2026-12-11T00:00:00+05:00"})
    order.status_history = history

    db.commit()

    return {
        "order_id": order.order_id,
        "status": "cancelled",
        "can_cancel": False,
        "can_change": False
    }, 200

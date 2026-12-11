from sqlalchemy.orm import Session
from app.models import OrderModel, MenuItemModel

def estimate_eta(items: list, db: Session) -> int:
    """
    Estimates preparation ETA in minutes based on active orders in the queue
    and the prep_time_minutes of the items in the current order.
    """
    # Find max prep time among current order items
    max_item_prep = 15
    menu_items = {m.id: m for m in db.query(MenuItemModel).all()}

    for item in items:
        item_id = item.get("item_id")
        m_item = menu_items.get(item_id)
        if m_item and m_item.prep_time_minutes:
            if m_item.prep_time_minutes > max_item_prep:
                max_item_prep = m_item.prep_time_minutes

    # Count active orders in queue (status in placed, preparing)
    active_orders_count = db.query(OrderModel).filter(
        OrderModel.status.in_(["placed", "preparing", "accepted"])
    ).count()

    # Base queue delay: 5 minutes per 3 active orders in queue
    queue_delay = (active_orders_count // 3) * 5

    total_eta = max_item_prep + queue_delay
    return max(10, total_eta)

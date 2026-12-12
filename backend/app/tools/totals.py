from sqlalchemy.orm import Session
from app.models import MenuItemModel
from math import ceil

def calculate_total(cart: dict, db: Session) -> dict:
    """
    Computes subtotal, tax (5%), and total for a cart using authoritative prices from the DB.
    """
    items = cart.get("items", [])
    subtotal = 0

    menu_items = {m.id: m for m in db.query(MenuItemModel).all()}

    for item in items:
        item_id = item.get("item_id")
        qty = item.get("qty", 1)
        menu_item = menu_items.get(item_id)

        if menu_item:
            unit_price = menu_item.price
            # Handle price deltas for deal selections if applicable
            selections = item.get("selections", {})
            if menu_item.type == "deal" and menu_item.slots:
                for slot in menu_item.slots:
                    slot_id = slot.get("slot_id")
                    selected_item_id = selections.get(slot_id)
                    if selected_item_id and slot.get("choices"):
                        for choice in slot["choices"]:
                            if choice.get("item_id") == selected_item_id:
                                unit_price += choice.get("price_delta", 0)
                                break

            item["unit_price"] = unit_price
            item["line_total"] = unit_price * qty
            subtotal += item["line_total"]
        else:
            # Fallback to existing unit price if item not found in DB
            unit_price = item.get("unit_price", 0)
            item["line_total"] = unit_price * qty
            subtotal += item["line_total"]

    tax = ceil(subtotal * 0.05)
    total = subtotal + tax

    cart["subtotal"] = subtotal
    cart["tax"] = tax
    cart["total"] = total
    return cart

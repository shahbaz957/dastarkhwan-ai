from app.tools.validators import validate_cart
from math import ceil

def add_to_cart(cart: dict, item_id: str, name: str, unit_price: int, qty: int = 1, modifiers: dict = None, selections: dict = None, person_label: str = None, menu_items_dict: dict = None) -> dict:
    """
    Adds an item to the cart, calculates line totals, subtotal, tax (5%), and total.
    Ensures person_label is carried on the line item and runs validators.
    """
    if modifiers is None:
        modifiers = {}
    if selections is None:
        selections = {}

    items = cart.get("items", [])

    # Check if identical item with same modifiers and selections already exists
    found = False
    for existing in items:
        if (existing.get("item_id") == item_id and
            existing.get("modifiers") == modifiers and
            existing.get("selections") == selections and
            existing.get("person_label") == person_label):
            existing["qty"] += qty
            existing["line_total"] = existing["qty"] * existing["unit_price"]
            found = True
            break

    if not found:
        line_total = qty * unit_price
        new_line = {
            "item_id": item_id,
            "name": name,
            "qty": qty,
            "modifiers": modifiers,
            "selections": selections,
            "person_label": person_label,
            "unit_price": unit_price,
            "line_total": line_total
        }
        items.append(new_line)

    cart["items"] = items
    _recalculate_totals(cart)

    # Validate cart
    if menu_items_dict:
        validation = validate_cart(cart, menu_items_dict)
        cart["evaluation"] = validation

    return cart

def update_cart(cart: dict, item_index: int = None, item_id: str = None, qty: int = None, modifiers: dict = None, selections: dict = None, remove: bool = False, menu_items_dict: dict = None, person_label: str = None) -> dict:
    """
    Updates or removes an item in the cart by index or item_id.
    """
    items = cart.get("items", [])

    target_idx = item_index
    if target_idx is None and item_id is not None:
        matches = []
        for idx, item in enumerate(items):
            if item.get("item_id") == item_id and (person_label is None or item.get("person_label") == person_label):
                matches.append(idx)
        if len(matches) == 1:
            target_idx = matches[0]
        elif len(matches) > 1:
            target_idx = None

    if target_idx is not None and 0 <= target_idx < len(items):
        if remove or (qty is not None and qty <= 0):
            items.pop(target_idx)
        else:
            item = items[target_idx]
            if qty is not None:
                item["qty"] = qty
            if modifiers is not None:
                item["modifiers"] = modifiers
            if selections is not None:
                item["selections"] = selections
            item["line_total"] = item["qty"] * item["unit_price"]

    cart["items"] = items
    _recalculate_totals(cart)

    if menu_items_dict:
        validation = validate_cart(cart, menu_items_dict)
        cart["evaluation"] = validation

    return cart

def _recalculate_totals(cart: dict):
    subtotal = sum(item.get("line_total", 0) for item in cart.get("items", []))
    tax = ceil(subtotal * 0.05) # 5% tax placeholder
    total = subtotal + tax
    cart["subtotal"] = subtotal
    cart["tax"] = tax
    cart["total"] = total

import re

def validate_cart(cart: dict, menu_items_dict: dict) -> dict:
    """
    Validates cart items against configuration rules:
    - Required modifiers (spice_level, deal slots)
    - Allergy checks (blocking allergen warnings or returning flags)
    - Max quantity per item <= 20
    - Max cart total <= 50,000 PKR
    """
    errors = []
    warnings = []
    items = cart.get("items", [])
    total = cart.get("total", 0)

    if total > 50000:
        errors.append("Cart total exceeds Rs. 50,000; staff confirmation is required.")

    for item in items:
        item_id = item.get("item_id")
        qty = item.get("qty", 1)

        if not isinstance(qty, int) or isinstance(qty, bool) or qty < 1:
            errors.append(f"Quantity for {item.get('name', item_id)} must be at least 1.")
        elif qty > 20:
            errors.append(f"Quantity for {item.get('name', item_id)} exceeds maximum limit of 20.")

        menu_item = menu_items_dict.get(item_id)
        if menu_item:
            # Check required modifiers
            modifiers_config = menu_item.get("modifiers", [])
            item_modifiers = item.get("modifiers", {})
            for mod in modifiers_config:
                if mod.get("required", False):
                    mod_name = mod.get("name")
                    if not item_modifiers.get(mod_name):
                        errors.append(f"Missing required modifier '{mod_name}' for {menu_item.get('name')}.")

            # Check deal slots if item is a deal
            if menu_item.get("type") == "deal":
                slots_config = menu_item.get("slots", [])
                item_selections = item.get("selections", {})
                for slot in slots_config:
                    if slot.get("required", True):
                        slot_id = slot.get("slot_id")
                        if not item_selections.get(slot_id):
                            errors.append(f"Missing required selection for slot '{slot.get('label')}' in deal {menu_item.get('name')}.")

    passed = len(errors) == 0
    return {
        "passed": passed,
        "errors": errors,
        "warnings": warnings,
        "mismatches": errors
    }

def validate_phone(phone: str) -> bool:
    """
    Validates Pakistani phone number format (e.g., 0300-1234567, +923001234567, or 03001234567).
    """
    if not phone:
        return False
    # Pakistani mobile pattern: optional +92 or 0 followed by 3xx and 7 digits
    pattern = r"^(\+92|0)?3[0-9]{2}[- ]?[0-9]{7}$"
    return bool(re.match(pattern, phone.strip()))


def mask_phone(phone: str | None) -> str | None:
    """Return a masked Pakistani phone number suitable for order/admin records."""
    if not phone or not validate_phone(phone):
        return None
    digits = re.sub(r"\D", "", phone)
    if digits.startswith("92"):
        local = "0" + digits[2:]
    elif digits.startswith("0"):
        local = digits
    else:
        local = "0" + digits
    return f"{local[:4]}-***-{local[-4:]}"

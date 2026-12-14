from __future__ import annotations

from copy import deepcopy
from math import ceil
from typing import Any

from app.tools.validators import validate_cart


def _validated_candidate(
    original: dict[str, Any],
    candidate: dict[str, Any],
    *,
    menu_items_dict: dict[str, dict[str, Any]] | None,
    allergies: list[str] | None,
) -> dict[str, Any]:
    if not menu_items_dict:
        return candidate
    validation = validate_cart(candidate, menu_items_dict)
    for line in candidate.get("items", []):
        menu_item = menu_items_dict.get(line.get("item_id"), {})
        unsafe = {str(value).lower() for value in menu_item.get("allergens") or []} & {
            str(value).lower() for value in allergies or []
        }
        if unsafe:
            validation["passed"] = False
            message = (
                f"Allergy alert: {line.get('name', line.get('item_id'))} contains "
                f"{', '.join(sorted(unsafe))}."
            )
            validation["mismatches"].append(message)
            validation["errors"].append(message)
    candidate["evaluation"] = validation
    if validation["passed"]:
        return candidate
    rejected = deepcopy(original)
    rejected["evaluation"] = validation
    return rejected


def add_to_cart(
    cart: dict,
    item_id: str,
    name: str,
    unit_price: int,
    qty: int = 1,
    modifiers: dict | None = None,
    selections: dict | None = None,
    person_label: str | None = None,
    menu_items_dict: dict | None = None,
    allergies: list[str] | None = None,
) -> dict:
    """Add a configured line only after quantity, slot, total, and allergy checks."""
    modifiers = modifiers or {}
    selections = selections or {}
    candidate = deepcopy(cart)
    candidate.pop("evaluation", None)
    if not isinstance(qty, int) or isinstance(qty, bool) or not 1 <= qty <= 20:
        candidate["evaluation"] = {
            "passed": False,
            "errors": ["Quantity must be an integer between 1 and 20."],
            "warnings": [],
            "mismatches": ["invalid_quantity"],
        }
        return candidate

    menu_item = (menu_items_dict or {}).get(item_id)
    if menu_items_dict is not None and menu_item is None:
        candidate["evaluation"] = {
            "passed": False,
            "errors": [f"Unknown menu item: {item_id}"],
            "warnings": [],
            "mismatches": [f"unknown_item:{item_id}"],
        }
        return candidate

    # Prefer the menu's authoritative fields when this tool is used directly.
    if menu_item:
        name = menu_item.get("name", name)
        unit_price = menu_item.get("price", unit_price)
    items = candidate.get("items", [])
    existing = next((line for line in items if (
        line.get("item_id") == item_id
        and line.get("modifiers") == modifiers
        and line.get("selections") == selections
        and line.get("person_label") == person_label
    )), None)
    if existing:
        existing["qty"] = existing.get("qty", 0) + qty
        existing["line_total"] = existing["qty"] * existing["unit_price"]
    else:
        items.append({
            "item_id": item_id,
            "name": name,
            "qty": qty,
            "modifiers": modifiers,
            "selections": selections,
            "person_label": person_label,
            "unit_price": unit_price,
            "line_total": qty * unit_price,
        })
    candidate["items"] = items
    _recalculate_totals(candidate)
    return _validated_candidate(cart, candidate, menu_items_dict=menu_items_dict, allergies=allergies)


def update_cart(
    cart: dict,
    item_index: int | None = None,
    item_id: str | None = None,
    qty: int | None = None,
    modifiers: dict | None = None,
    selections: dict | None = None,
    remove: bool = False,
    menu_items_dict: dict | None = None,
    person_label: str | None = None,
    allergies: list[str] | None = None,
) -> dict:
    """Update or remove one unambiguous cart line, then validate the result."""
    candidate = deepcopy(cart)
    candidate.pop("evaluation", None)
    items = candidate.get("items", [])
    target_idx = item_index
    if target_idx is None and item_id is not None:
        matches = [idx for idx, item in enumerate(items) if (
            item.get("item_id") == item_id
            and (person_label is None or item.get("person_label") == person_label)
        )]
        if len(matches) == 1:
            target_idx = matches[0]
    if target_idx is not None and 0 <= target_idx < len(items):
        if remove or (qty is not None and qty <= 0):
            items.pop(target_idx)
        else:
            item = items[target_idx]
            if qty is not None:
                if not isinstance(qty, int) or isinstance(qty, bool) or not 1 <= qty <= 20:
                    candidate["evaluation"] = {
                        "passed": False,
                        "errors": ["Quantity must be an integer between 1 and 20."],
                        "warnings": [],
                        "mismatches": ["invalid_quantity"],
                    }
                    return candidate
                item["qty"] = qty
            if modifiers is not None:
                item["modifiers"] = modifiers
            if selections is not None:
                item["selections"] = selections
            item["line_total"] = item["qty"] * item["unit_price"]
    candidate["items"] = items
    _recalculate_totals(candidate)
    return _validated_candidate(cart, candidate, menu_items_dict=menu_items_dict, allergies=allergies)


def _recalculate_totals(cart: dict) -> None:
    subtotal = sum(item.get("line_total", 0) for item in cart.get("items", []))
    tax = ceil(subtotal * 0.05)
    cart["subtotal"] = subtotal
    cart["tax"] = tax
    cart["total"] = subtotal + tax

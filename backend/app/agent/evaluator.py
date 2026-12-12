"""Compare explicit item requests in the transcript with the final cart."""
from __future__ import annotations

import re
from sqlalchemy.orm import Session
from app.agent.state import DastarkhwanAgentState
from app.models import MenuItemModel


def evaluate_order(state: DastarkhwanAgentState, db: Session) -> dict:
    menu = db.query(MenuItemModel).all()
    requested: dict[str, int] = {}
    requested_spice: dict[str, str] = {}
    requested_mayo: dict[tuple[str, str], str] = {}
    requested_drink: dict[str, str] = {}
    for turn in state.get("messages", state.get("transcript", [])):
        if turn.get("role") != "user":
            continue
        text = str(turn.get("content", "")).lower()
        group_edit = bool(re.search(r"\bperson\s*\d+\b", text) and re.search(r"\b(no|without|remove|kam|bina)\s+mayo\b", text))
        for item in menu:
            terms = [item.name, item.id, *(item.aliases or [])]
            if not any(term and term.lower() in text for term in terms):
                continue
            if "spicy" in text or "tez mirch" in text:
                requested_spice[item.id] = "spicy"
            elif "mild" in text or "kam mirch" in text or "not spicy" in text:
                requested_spice[item.id] = "mild"
            elif "medium" in text:
                requested_spice[item.id] = "medium"
            person_match = re.search(r"\bperson\s*(\d+)\b", text)
            if person_match and re.search(r"\b(no|without|remove|kam|bina)\s+mayo\b", text):
                requested_mayo[(item.id, f"Person {person_match.group(1)}")] = "no_mayo"
            if item.type == "deal":
                for drink in ("pepsi", "coke", "7up"):
                    if drink in text:
                        requested_drink[item.id] = {"pepsi": "pepsi_345ml", "coke": "coke_345ml", "7up": "7up_345ml"}[drink]
                        break
            if group_edit:
                continue
            qty_match = re.search(r"\b(\d+)\b", text)
            qty = int(qty_match.group(1)) if qty_match else (2 if re.search(r"\b(do|two)\b", text) else 1)
            if re.search(r"\b(remove|hata|nikaal|cancel)\b", text):
                requested[item.id] = max(0, requested.get(item.id, 0) - qty)
            else:
                requested[item.id] = requested.get(item.id, 0) + qty
    actual: dict[str, int] = {}
    cart_items = (state.get("cart") or {}).get("items", [])
    for line in cart_items:
        actual[line["item_id"]] = actual.get(line["item_id"], 0) + int(line.get("qty", 1))
    mismatches = []
    for item_id in sorted(set(requested) | set(actual)):
        if requested.get(item_id, 0) != actual.get(item_id, 0):
            category = "wrong_qty" if item_id in requested and item_id in actual else "wrong_item"
            mismatches.append(f"{category}:{item_id}:requested={requested.get(item_id, 0)}:cart={actual.get(item_id, 0)}")
    for item_id, spice in requested_spice.items():
        matching = [line for line in cart_items if line.get("item_id") == item_id]
        if not any((line.get("modifiers") or {}).get("spice_level") == spice for line in matching):
            mismatches.append(f"wrong_modifier:{item_id}:spice_level={spice}")
    for (item_id, person_label), mayo in requested_mayo.items():
        matching = [line for line in cart_items if line.get("item_id") == item_id and line.get("person_label") == person_label]
        if not any((line.get("modifiers") or {}).get("mayo") == mayo for line in matching):
            mismatches.append(f"wrong_modifier:{item_id}:{person_label}:mayo={mayo}")
    for item_id, drink in requested_drink.items():
        matching = [line for line in cart_items if line.get("item_id") == item_id]
        if not any((line.get("selections") or {}).get("drink") == drink for line in matching):
            mismatches.append(f"wrong_selection:{item_id}:drink={drink}")
    evaluation = {"passed": not mismatches, "mismatches": mismatches}
    return {"evaluation": evaluation, "handoff": bool(mismatches), "handoff_reason": "evaluation_mismatch" if mismatches else None}

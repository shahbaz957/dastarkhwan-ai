"""Compare explicit item requests in the transcript with the final cart."""
from __future__ import annotations

import re
from sqlalchemy.orm import Session
from app.agent.state import DastarkhwanAgentState
from app.models import MenuItemModel


def evaluate_order(state: DastarkhwanAgentState, db: Session) -> dict:
    menu = db.query(MenuItemModel).all()
    requested: dict[str, int] = {}
    for turn in state.get("transcript", []):
        if turn.get("role") != "user":
            continue
        text = str(turn.get("content", "")).lower()
        if re.search(r"\bperson\s*\d+\b", text) and re.search(r"\b(no|without|remove|kam|bina)\s+mayo\b", text):
            continue
        for item in menu:
            terms = [item.name, item.id, *(item.aliases or [])]
            if not any(term and term.lower() in text for term in terms):
                continue
            qty_match = re.search(r"\b(\d+)\b", text)
            qty = int(qty_match.group(1)) if qty_match else (2 if re.search(r"\b(do|two)\b", text) else 1)
            if re.search(r"\b(remove|hata|nikaal|cancel)\b", text):
                requested[item.id] = max(0, requested.get(item.id, 0) - qty)
            else:
                requested[item.id] = requested.get(item.id, 0) + qty
    actual: dict[str, int] = {}
    for line in (state.get("cart") or {}).get("items", []):
        actual[line["item_id"]] = actual.get(line["item_id"], 0) + int(line.get("qty", 1))
    mismatches = []
    for item_id in sorted(set(requested) | set(actual)):
        if requested.get(item_id, 0) != actual.get(item_id, 0):
            category = "wrong_qty" if item_id in requested and item_id in actual else "wrong_item"
            mismatches.append(f"{category}:{item_id}:requested={requested.get(item_id, 0)}:cart={actual.get(item_id, 0)}")
    evaluation = {"passed": not mismatches, "mismatches": mismatches}
    return {"evaluation": evaluation, "handoff": bool(mismatches), "handoff_reason": "evaluation_mismatch" if mismatches else None}

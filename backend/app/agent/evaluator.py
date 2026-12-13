"""Compare explicit item requests in the transcript with the final cart."""
from __future__ import annotations

import re
from sqlalchemy.orm import Session
from app.agent.order_node import _extract_qty
from app.agent.state import DastarkhwanAgentState
from app.models import MenuItemModel


def evaluate_order(state: DastarkhwanAgentState, db: Session) -> dict:
    menu = db.query(MenuItemModel).all()
    requested: dict[str, int] = {}
    requested_spice: dict[str, str] = {}
    requested_mayo: dict[tuple[str, str], str] = {}
    requested_drink: dict[str, str] = {}
    pending_clarify_kind: str | None = None
    pending_clarify_qty: int = 1

    for turn in state.get("messages", state.get("transcript", [])):
        if turn.get("role") != "user":
            continue
        text = str(turn.get("content", "")).lower()
        group_edit = bool(re.search(r"\bperson\s*\d+\b", text) and re.search(r"\b(no|without|remove|kam|bina)\s+mayo\b", text))

        if pending_clarify_kind == "biryani":
            resolved_id = (
                "chicken_biryani" if any(k in text for k in ("chicken", "چکن")) else
                "beef_biryani" if any(k in text for k in ("beef", "بیف")) else
                None
            )
            if resolved_id:
                qty = _extract_qty(text, allow_do=True)
                if qty == 1 and pending_clarify_qty > 1:
                    qty = pending_clarify_qty
                requested[resolved_id] = requested.get(resolved_id, 0) + qty
                pending_clarify_kind = None
                pending_clarify_qty = 1
                continue
        elif pending_clarify_kind == "karahi":
            resolved_id = (
                "chicken_karahi_half" if any(k in text for k in ("half", "aadhi", "آدھی", "ہاف")) else
                "chicken_karahi_full" if any(k in text for k in ("full", "poori", "پوری", "فل")) else
                None
            )
            if resolved_id:
                qty = _extract_qty(text, allow_do=True)
                if qty == 1 and pending_clarify_qty > 1:
                    qty = pending_clarify_qty
                requested[resolved_id] = requested.get(resolved_id, 0) + qty
                pending_clarify_kind = None
                pending_clarify_qty = 1
                continue

        # Check ambiguous biryani or karahi waiting on clarification
        has_generic_biryani = bool(re.search(r"بریانی|\bbiryani\b", text))
        has_biryani_variant = any(k in text for k in ("chicken", "beef", "چکن", "بیف", "deal 2", "deal do", "ڈیل 2"))
        if has_generic_biryani and not has_biryani_variant:
            pending_clarify_kind = "biryani"
            pending_clarify_qty = _extract_qty(text, allow_do=True)
            continue

        has_generic_karahi = any(k in text for k in ("karahi", "karhai", "کڑاہی"))
        has_karahi_size = any(k in text for k in ("half", "full", "aadhi", "poori", "آدھی", "پوری", "ہاف", "فل"))
        if has_generic_karahi and not has_karahi_size:
            pending_clarify_kind = "karahi"
            pending_clarify_qty = _extract_qty(text, allow_do=True)
            continue

        # Match non-overlapping longest spans across menu items
        mentions = []
        for item in menu:
            terms = [item.name, item.id, item.id.replace("_", " "), *(item.aliases or [])]
            for term in sorted({t for t in terms if t}, key=len, reverse=True):
                match = re.search(re.escape(term.lower()), text)
                if match:
                    mentions.append((match.start(), match.end(), item))
        selected = []
        for hit in sorted(mentions, key=lambda h: (h[0], -(h[1] - h[0]))):
            if any(hit[0] < prev[1] and hit[1] > prev[0] for prev in selected):
                continue
            if not any(hit[2].id == prev[2].id for prev in selected):
                selected.append(hit)

        deal_items = [h[2] for h in selected if h[2].type == "deal"]
        if deal_items:
            slot_ids = {c.get("item_id") for d in deal_items for s in (d.slots or []) for c in s.get("choices", [])}
            selected = [h for h in selected if h[2].type == "deal" or h[2].id not in slot_ids]

        for idx, (start, _, item) in enumerate(selected):
            prev_end = selected[idx - 1][1] if idx else 0
            before = text[prev_end:start]
            if any(t in text for t in ("spicy", "tez mirch", "تیز مرچ")):
                requested_spice[item.id] = "spicy"
            elif any(t in text for t in ("mild", "kam mirch", "not spicy", "کم مرچ", "ہلکی مرچ")):
                requested_spice[item.id] = "mild"
            elif any(t in text for t in ("medium", "درمیانی")):
                requested_spice[item.id] = "medium"
            person_match = re.search(r"\bperson\s*(\d+)\b", text)
            if person_match and re.search(r"\b(no|without|remove|kam|bina)\s+mayo\b", text):
                requested_mayo[(item.id, f"Person {person_match.group(1)}")] = "no_mayo"
            if item.type == "deal":
                for drink, drink_id in (
                    ("pepsi", "pepsi_345ml"),
                    ("پیپسی", "pepsi_345ml"),
                    ("پپسی", "pepsi_345ml"),
                    ("coke", "coke_345ml"),
                    ("کوک", "coke_345ml"),
                    ("7up", "sevenup_345ml"),
                    ("seven up", "sevenup_345ml"),
                    ("سیون اپ", "sevenup_345ml"),
                ):
                    if drink in text:
                        requested_drink[item.id] = drink_id
                        break
            if group_edit:
                continue
            qty_source = before if len(selected) > 1 else text
            qty = _extract_qty(qty_source, allow_do=("deal" not in qty_source))
            if re.search(r"\b(remove|hata|nikaal|cancel)\b", text) or any(w in text for w in ("ہٹا", "نکال")):
                requested[item.id] = max(0, requested.get(item.id, 0) - qty)
            else:
                requested[item.id] = requested.get(item.id, 0) + qty
    from app.agent.state import cart_as_payload

    actual: dict[str, int] = {}
    cart_items = cart_as_payload(state).get("items", [])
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
    # Keep verification in sync — routing/save previously read the wrong field.
    return {
        "evaluation": evaluation,
        "verification": evaluation,
        "handoff": bool(mismatches),
        "handoff_reason": "evaluation_mismatch" if mismatches else None,
    }

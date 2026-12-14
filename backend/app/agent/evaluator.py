"""Compare explicit item requests in the transcript with the final cart."""
from __future__ import annotations

import re
from sqlalchemy.orm import Session
from app.agent.order_node import _extract_qty
from app.agent.state import DastarkhwanAgentState
from app.models import MenuItemModel
from app.agent.order_node import NUMBER_WORDS, find_menu_mentions, normalize_menu_text, quantity_before



# Match explicit SET commands only. Number-before-item requests remain additive.
_NUMBER = r"(?:\d+|" + "|".join(map(re.escape, sorted(NUMBER_WORDS, key=len, reverse=True))) + ")"


def parse_quantity_edit(message: str) -> tuple[str, int] | None:
    text = normalize_menu_text(message).strip().rstrip(".!?،۔").strip()
    patterns = (
        rf"(?P<item>.+?)\s+(?P<qty>{_NUMBER})\s+(?:کر\s*(?:دو|دیں|دے)|کرو|kar\s*(?:do|dein|den)|kardo|kar\s+de|karo)",
        rf"(?:set|change|make)\s+(?:the\s+)?(?P<item>.+?)\s+(?:quantity\s+)?to\s+(?P<qty>{_NUMBER})",
    )
    for pattern in patterns:
        match = re.fullmatch(pattern, text)
        if not match:
            continue
        item = match.group("item").strip()
        # Do not reinterpret explicit additions, negations, removals, or group orders.
        if re.search(r"\b(?:add|more|extra|also|aur|bhi|not|no|nahi|nahin|mat|remove|cancel|person|and)\b|اور|مزید|بھی|ایڈ|شامل|نہیں|ہٹا|مت\s", item):
            return None
        token = match.group("qty")
        qty = int(token) if token.isdecimal() else NUMBER_WORDS[token]
        return item, qty
    return None


def resolve_quantity_edit(edit: tuple[str, int], menu) -> tuple[str, int] | None:
    item, qty = edit
    # Only accept an exact, unambiguous menu reference. Never guess a dish.
    matches = find_menu_mentions(item, menu)
    if len(matches) != 1 or matches[0][0] != 0 or matches[0][1] != len(item):
        return None
    return matches[0][2].id, qty


def evaluate_order(state: DastarkhwanAgentState, db: Session) -> dict:
    menu = db.query(MenuItemModel).all()
    requested: dict[str, int] = {}
    requested_spice: dict[str, str] = {}
    requested_mayo: dict[tuple[str, str], str] = {}
    requested_drink: dict[str, str] = {}
    pending_clarify_kind: str | None = None
    pending_clarify_qty: int = 1

    messages = state.get("messages", state.get("transcript", []))
    history_start = max(0, int(state.get("order_history_start", 0) or 0))
    for turn in messages[history_start:]:
        if turn.get("role") != "user":
            continue
        text = normalize_menu_text(str(turn.get("content", "")))
        group_edit = bool(re.search(r"\bperson\s*\d+\b", text) and re.search(r"\b(no|without|remove|kam|bina)\s+mayo\b", text))
        edit = parse_quantity_edit(text)
        if edit is not None:
            resolved = resolve_quantity_edit(edit, menu)
            if resolved is not None:
                item_id, qty = resolved
                if 1 <= qty <= 20 and requested.get(item_id, 0) > 0:
                    requested[item_id] = qty
            continue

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

        mentions = find_menu_mentions(text, menu)
        for index, (start, end, item) in enumerate(mentions):
            previous_end = mentions[index - 1][1] if index else 0
            prefix = text[previous_end:start]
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
            qty = 1 if item.type == "deal" else quantity_before(prefix)
            if re.search(r"\b(remove|hata|nikaal|cancel)\b|ہٹا|نکال", text):
                remove_qty = quantity_before(prefix, default=None)
                requested[item.id] = (0 if remove_qty is None else max(0, requested.get(item.id, 0) - remove_qty))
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

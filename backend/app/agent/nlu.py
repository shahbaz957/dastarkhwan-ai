from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app.agent.lang_prefs import normalize_reply_language
from app.agent.llm import get_llm
from app.models import MenuItemModel


def prefers_urdu(state: dict[str, Any], text: str = "") -> bool:
    from app.agent.lang_prefs import wants_urdu_reply

    return wants_urdu_reply({**state, "reply_text": text or state.get("reply_text", "")})


def is_vague_confirmation(text: str) -> bool:
    lowered = text.strip().lower()
    vague_exact = {
        "ji", "jee", "hmm", "hmmm", "achha", "acha", "ok?", "shayad", "maybe",
        "جی", "ہمم", "اچھا", "شاید",
    }
    if lowered in vague_exact:
        return True
    if any(w in lowered for w in ("shayad", "maybe", "pata nahi", "شاید", "پتا نہیں")):
        return True
    return False


def build_menu_catalog(menu_rows: list[MenuItemModel]) -> list[dict[str, Any]]:
    catalog = []
    for m in menu_rows:
        entry: dict[str, Any] = {
            "id": m.id,
            "name": m.name,
            "price": m.price,
            "category": m.category,
            "available": m.available,
            "type": m.type or "item",
            "aliases": m.aliases or [],
            "tags": m.tags or [],
            "allergens": m.allergens or [],
        }
        if m.modifiers:
            entry["modifiers"] = m.modifiers
        if m.slots:
            entry["slots"] = m.slots
        catalog.append(entry)
    return catalog


def plan_turn_with_llm(
    *,
    user_message: str,
    state: dict[str, Any],
    db: Session,
) -> dict[str, Any] | None:
    """Ask Groq LLM to turn Urdu/Roman-Urdu/English speech into structured tool operations.

    Prices, tax, stock, allergies, totals, and hard limits are NEVER decided by this output;
    downstream Python tools verify and compute every fact.
    """
    menu_rows = db.query(MenuItemModel).all()
    catalog = build_menu_catalog(menu_rows)
    cart = state.get("cart") or {"items": [], "subtotal": 0, "tax": 0, "total": 0}
    cart_summary = [
        {
            "index": idx,
            "item_id": line.get("item_id"),
            "name": line.get("name"),
            "qty": line.get("qty", 1),
            "modifiers": line.get("modifiers") or {},
            "selections": line.get("selections") or {},
            "person_label": line.get("person_label"),
        }
        for idx, line in enumerate(cart.get("items", []))
    ]
    history = [
        {"role": m.get("role"), "content": m.get("content")}
        for m in (state.get("messages") or [])[-7:-1]
        if isinstance(m, dict) and m.get("content")
    ]

    system_prompt = (
        "You are the NLU planner for Dastarkhwan AI, a Pakistani restaurant ordering assistant "
        "(fluent in Urdu script, Roman Urdu, and English).\n"
        "Convert the customer's latest message into a strict JSON action plan using ONLY the menu catalog.\n\n"
        "CRITICAL RULES:\n"
        "1. NEVER invent an item_id. Only use exact `id` values from MENU_CATALOG.\n"
        "2. Ambiguous items MUST clarify instead of guessing:\n"
        "   - Generic 'karahi'/'کڑاہی' without half/full -> intent='clarify', clarify_kind='karahi', clarify_qty=<qty>.\n"
        "   - Generic 'biryani'/'بریانی' without chicken/beef -> intent='clarify', clarify_kind='biryani', clarify_qty=<qty>.\n"
        "   - Generic 'bottle'/'بوتل'/'drink'/'cold drink'/'مشروب' (or asking what drinks/bottles you have) without naming Pepsi/Coke/7up -> intent='menu_question', list the available drinks from catalog (Pepsi 345ml, Coke 345ml, 7up 345ml, Rs 120) and ask which one they want.\n"
        "   - 'deal_2' without choosing a drink (pepsi_345ml/coke_345ml/sevenup_345ml) -> intent='clarify', clarify_kind='deal_drink', clarify_qty=<qty>.\n"
        "   - 'do naan do' (ambiguous quantity vs verb 'give') -> intent='clarify', clarify_kind='quantity'.\n"
        "3. Look at RECENT_HISTORY and PENDING_ITEM to resolve follow-ups like 'چکن', 'بیف', 'آدھی', 'پیپسی ڈال دو', 'اسے دو کر دو'.\n"
        "4. Look at CURRENT_CART:\n"
        "   - If user adds an item while cart already has items ('ایک بوتل بھی ایڈ کر دو', 'aur 2 naan'), use op='add' (or menu_question if drink wasn't specified!). NEVER overwrite existing cart items.\n"
        "   - If user edits qty/spice/mayo of an existing item ('nahi 2 kar dein', 'ek spicy kar do', 'Person 1 no mayo'), use op='update' with target_index.\n"
        "   - If user removes an item ('raita hata dein', 'نان نکال دو'), use op='remove' with target_index.\n"
        "   - If user replaces an item ('biryani hata ke tikka kar do'), emit op='remove' AND op='add'.\n"
        "5. Confirmations (when NEEDS_CONFIRMATION is true):\n"
        "   - Clear explicit yes ('haan', 'yes', 'confirm', 'ہاں', 'جی ہاں', 'کنفرم کر دیں', 'پکا کر دو', 'ٹھیک ہے') -> intent='confirm_order'.\n"
        "   - Vague/hesitant ('ji', 'jee', 'hmm', 'shayad', 'جی', 'اچھا', 'شاید') -> intent='reject_confirm'.\n"
        "   - Any new item, question, or change -> intent='cart_action' or 'menu_question' (NOT confirm_order).\n"
        "6. Allergies: extract ['tree_nuts'|'milk'|'gluten'] ONLY if user states an allergy.\n"
        "7. For veg questions ('koi veg option hai? ek daal fry kar dein'), if they also ordered an item, set intent='cart_action' with operations AND put the veg answer in note_ur/note_en.\n"
        "8. For greetings ('ہیلو', 'السلام علیکم', 'hello', 'hi') when no food is ordered -> intent='greeting'.\n"
        "9. For complaints/manager/human/special order -> intent='complaint'.\n"
        "10. For table reservation -> intent='booking'. For order tracking/cancel -> intent='status' or 'cancel_order'. For cart inquiry -> intent='check_cart'. For sales analytics -> intent='analytics'.\n"
        "11. REPLY_LANGUAGE in payload is fixed for this session turn: if 'ur', write reply_ur only (Urdu script); if 'en', write reply_en only (English). Do not mix languages in the active reply field.\n"
        "12. Short drink answers ('Pepsi', 'پیپسی', 'Coke', '7up') after a drink question -> intent='cart_action' with op='add' and correct drink item_id.\n\n"
        "Return ONLY valid JSON matching:\n"
        "{\n"
        '  "intent": "greeting"|"menu_question"|"cart_action"|"confirm_order"|"reject_confirm"|"check_cart"|"booking"|"status"|"cancel_order"|"complaint"|"analytics"|"clarify",\n'
        '  "allergies": [string],\n'
        '  "operations": [\n'
        '    {"op":"add"|"update"|"remove", "item_id":string|null, "target_index":int|null, "qty":int|null, "spice_level":"mild"|"medium"|"spicy"|"extra_spicy"|null, "mayo":"no_mayo"|null, "selections":{"main":string,"drink":string}|null, "person_label":string|null}\n'
        "  ],\n"
        '  "pickup_time_text": string|null,\n'
        '  "clarify_kind": "karahi"|"biryani"|"deal_drink"|"quantity"|"other"|null,\n'
        '  "clarify_qty": int|null,\n'
        '  "reply_ur": string|null,\n'
        '  "reply_en": string|null\n'
        "}"
    )

    payload = {
        "MENU_CATALOG": catalog,
        "CURRENT_CART": cart_summary,
        "RECENT_HISTORY": history,
        "NEEDS_CONFIRMATION": bool(state.get("needs_confirmation", False)),
        "PENDING_ITEM": state.get("pending_item"),
        "PENDING_QTY": state.get("pending_qty"),
        "KNOWN_ALLERGIES": state.get("allergies") or [],
        "USER_MESSAGE": user_message,
        "REPLY_LANGUAGE": normalize_reply_language(state.get("reply_language")),
    }

    try:
        llm = get_llm()
        response = llm.invoke(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ]
        )
        raw = str(getattr(response, "content", "") or "").strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        parsed = json.loads(raw.strip())
        if isinstance(parsed, dict) and parsed.get("intent"):
            return parsed
    except Exception as exc:
        print(f"NLU planner error: {exc}")
        return None
    return None

from sqlalchemy.orm import Session
from app.agent.llm import invoke_llm_safely
from app.agent.state import DastarkhwanAgentState
from app.tools.search_menu import search_menu
from app.tools.cart import add_to_cart, update_cart
from app.tools.totals import calculate_total
from app.tools.eta import estimate_eta
from app.tools.booking import normalize_reservation_time
from app.models import MenuItemModel, IngredientModel, RecipeModel
from datetime import datetime, timedelta
from pathlib import Path
import json
from uuid import uuid4
from app.ops.inventory import _block_dishes
from app.agent.lang_prefs import wants_urdu_reply
from app.agent.plan_executor import execute_llm_plan
import re


def _drink_id_from_message(msg_lower: str) -> str | None:
    if re.search(r"pepsi|پیپسی", msg_lower):
        return "pepsi_345ml"
    if re.search(r"coke|coca|کوک", msg_lower):
        return "coke_345ml"
    if re.search(r"7\s*up|seven\s*up|sevenup|سیون", msg_lower):
        return "sevenup_345ml"
    return None


_URDU_NUMBERS = {
    "ایک": 1,
    "اک": 1,
    "دو": 2,
    "تین": 3,
    "چار": 4,
    "پانچ": 5,
    "چھ": 6,
    "سات": 7,
    "آٹھ": 8,
    "نو": 9,
    "دس": 10,
}

_ROMAN_NUMBERS = {
    "ek": 1,
    "aik": 1,
    "one": 1,
    "two": 2,
    "teen": 3,
    "three": 3,
    "chaar": 4,
    "char": 4,
    "four": 4,
    "paanch": 5,
    "panch": 5,
    "five": 5,
}


def _extract_qty(text: str, *, allow_do: bool = True) -> int:
    cleaned = re.sub(r"\b(?:deal|ڈیل)\s*(?:\d+|do|دو)\b|\b7\s*up\b|\b345\s*ml\b", " ", text)
    digit_match = re.search(r"\b(\d+)\b", cleaned)
    if digit_match:
        return int(digit_match.group(1))
    for word, val in _URDU_NUMBERS.items():
        if re.search(rf"(?<!\S){re.escape(word)}(?!\S)", cleaned):
            return val
    for word, val in _ROMAN_NUMBERS.items():
        if re.search(rf"\b{re.escape(word)}\b", cleaned):
            return val
    if allow_do and re.search(r"\bdo\b", cleaned):
        return 2
    return 1


def _extract_spice(text: str) -> str | None:
    if any(t in text for t in ("extra spicy", "extra_spicy", "bohat spicy", "بہت تیز")):
        return "extra_spicy"
    if any(t in text for t in ("mild", "kam mirch", "zyada spicy nahi", "not spicy", "کم مرچ", "ہلکی مرچ", "مرچ کم")):
        return "mild"
    if any(t in text for t in ("spicy", "tez mirch", "تیز مرچ", "مصالحہ دار")):
        return "spicy"
    if any(t in text for t in ("medium", "درمیانی")):
        return "medium"
    return None


def _prefers_urdu(state: DastarkhwanAgentState, user_message: str) -> bool:
    return wants_urdu_reply({**state, "reply_text": user_message})


def _extract_order_with_llm(user_message: str, menu_items_list: list[MenuItemModel]) -> dict | None:
    """Use Groq LLM strictly to map natural Urdu/Roman-Urdu speech into menu IDs & quantities."""
    catalog = [
        {
            "id": m.id,
            "name": m.name,
            "available": m.available,
            "aliases": m.aliases or [],
            "slots": [s.get("slot_id") for s in (m.slots or [])] if m.type == "deal" else [],
        }
        for m in menu_items_list
    ]
    system_prompt = (
        "You extract restaurant order items from Urdu, Roman Urdu, or English customer speech. "
        "ONLY use item_id values present in the provided menu catalog. Never invent dishes or prices. "
        "If the customer says 'biryani' without specifying chicken or beef, return action='clarify' with "
        "clarification_urdu='چکن بریانی چاہیے یا بیف بریانی؟'. "
        "If the customer says 'karahi' without half or full, return action='clarify' with "
        "clarification_urdu='ہاف کڑاہی چاہیے یا فل کڑاہی؟'. "
        "Return ONLY valid JSON: "
        '{"action":"add"|"clarify"|"unknown","items":[{"item_id":str,"qty":int,"spice_level":"mild"|"medium"|"spicy"|null,"drink":"pepsi_345ml"|"coke_345ml"|"sevenup_345ml"|null,"main":"chicken_biryani"|"beef_biryani"|null}],"clarification_urdu":str|null}'
    )
    prompt = f"Menu catalog: {json.dumps(catalog, ensure_ascii=False)}\nCustomer message: {user_message}"
    raw = invoke_llm_safely([prompt], system_prompt=system_prompt)
    try:
        clean = raw.strip()
        if clean.startswith("```"):
            clean = clean.split("```")[1]
            if clean.startswith("json"):
                clean = clean[4:]
        parsed = json.loads(clean.strip())
        if isinstance(parsed, dict) and parsed.get("action") in ("add", "clarify", "unknown"):
            return parsed
    except Exception:
        return None
    return None


NUMBER_WORDS = {
    "one": 1, "ek": 1, "aik": 1, "ایک": 1,
    "two": 2, "do": 2, "دو": 2,
    "three": 3, "teen": 3, "تین": 3,
    "four": 4, "char": 4, "chaar": 4, "چار": 4,
    "five": 5, "panch": 5, "paanch": 5, "پانچ": 5,
    "six": 6, "che": 6, "chhe": 6, "چھ": 6,
    "seven": 7, "saat": 7, "سات": 7,
    "eight": 8, "aath": 8, "آٹھ": 8,
    "nine": 9, "nau": 9, "نو": 9,
    "ten": 10, "das": 10, "دس": 10,
}


def quantity_before(text: str, default: int | None = 1) -> int | None:
    # Only inspect the prefix of the menu mention, never numbers in product IDs.
    text = re.sub(r"\bperson\s+\d+\b", " ", text.lower())
    tokens = re.findall(r"\b\w+\b", text)
    for token in reversed(tokens):
        if token.isdecimal():
            return int(token)
        if token in NUMBER_WORDS:
            return NUMBER_WORDS[token]
    return default


def normalize_menu_text(text: str) -> str:
    text = text.lower()
    # Common Urdu STT spelling variants for karahi.
    text = re.sub(r"(?<!\w)(?:کڑائی|کڑای|کڑاہی|کڑاہى)(?!\w)", "کڑاہی", text)

    size = r"full|half|poori|puri|aadhi|adhi|فل|فُل|ہاف|پوری|آدھی"
    meat = r"chicken|mutton|چکن|مٹن"
    dish = r"karahi|karhai|کڑاہی"

    def canonical(match: re.Match) -> str:
        kind = match.group("meat")
        portion = match.group("size")
        kind = "mutton" if kind in ("mutton", "مٹن") else "chicken"
        portion = "half" if portion in ("half", "aadhi", "adhi", "ہاف", "آدھی") else "full"
        return f"{kind} karahi {portion}"

    for pattern in (
        rf"(?<!\w)(?P<size>{size})\s+(?P<meat>{meat})\s+(?:{dish})(?!\w)",
        rf"(?<!\w)(?P<meat>{meat})\s+(?P<size>{size})\s+(?:{dish})(?!\w)",
        rf"(?<!\w)(?P<meat>{meat})\s+(?:{dish})\s+(?P<size>{size})(?!\w)",
    ):
        text = re.sub(pattern, canonical, text)

    text = re.sub(
        r"(?<!\w)(?:ایک|ek|aik|one|1)\s+(?:kilo|kg|کلو)\s+(?:chicken\s+karahi|chicken\s+karhai|چکن\s+کڑاہی)(?!\w)(?:\s+full\b)?",
        "1 chicken karahi full", text,
    )
    return text


def find_menu_mentions(msg_lower, menu_items_list):
    # Resolve every distinct menu mention in the turn. Longest aliases win so
    # "beef biryani" is not mistaken for the generic "biryani" alias.
    mentions = []
    for row in menu_items_list:
        terms = [row.name, row.id.replace("_", " "), *(row.aliases or [])]
        if row.id == "chicken_karahi_full":
            terms.append("full karahi")
        elif row.id == "chicken_karahi_half":
            terms.append("half karahi")
        for term in sorted({t for t in terms if t}, key=len, reverse=True):
            match = re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", msg_lower, flags=re.IGNORECASE)
            if match:
                mentions.append((match.start(), match.end(), row))
    selected_mentions = []
    for hit in sorted(mentions, key=lambda h: (h[0], -(h[1] - h[0]))):
        if any(hit[0] < prev[1] and hit[1] > prev[0] for prev in selected_mentions):
            continue
        if not any(hit[2].id == prev[2].id for prev in selected_mentions):
            selected_mentions.append(hit)
    selected_mentions.sort(key=lambda h: h[0])
    if len(selected_mentions) > 1:
        deal_rows = [hit[2] for hit in selected_mentions if hit[2].type == "deal"]
        slot_items = {choice.get("item_id") for deal in deal_rows for slot in (deal.slots or [])
                      for choice in slot.get("choices", [])}
        if deal_rows:
            selected_mentions = [hit for hit in selected_mentions
                                 if hit[2].type == "deal" or hit[2].id not in slot_items]
    return selected_mentions


def order_node(state: DastarkhwanAgentState, db: Session) -> dict:
    """
    Order node that processes user message, resolves 'do' ambiguity (2 vs give),
    searches menu items via tools, updates cart using authoritative DB prices,
    and constructs response reply text with zero hallucinated numbers.
    """
    user_message = state.get("reply_text", "")
    msg_lower = normalize_menu_text(user_message)
    urdu_mode = _prefers_urdu(state, user_message)

    plan = state.get("llm_plan")
    if isinstance(plan, dict) and plan.get("intent"):
        planned = execute_llm_plan(state, plan, db)
        if planned is not None:
            planned["llm_plan"] = None
            return planned
    pickup_request = bool(re.search(r"\b(pickup|pick up)\b", msg_lower) and
                          re.search(r"\b(kal|tomorrow|parson|raat|shaam|today|aaj)\b", msg_lower))
    cart = state.get("cart", {"items": [], "subtotal": 0, "tax": 0, "total": 0})
    session_id = state.get("session_id", "demo-session-1")

    allergy_terms = {
        "peanut": "tree_nuts",
        "peanuts": "tree_nuts",
        "nut": "tree_nuts",
        "nuts": "tree_nuts",
        "tree nut": "tree_nuts",
        "tree nuts": "tree_nuts",
        "milk": "milk",
        "dairy": "milk",
        "gluten": "gluten",
        "مونگ پھلی": "tree_nuts",
        "دودھ": "milk",
        "گلوٹین": "gluten",
    }
    allergies = list(state.get("allergies", []))
    allergy_disclosed = any(
        term in msg_lower for term in ("allergy", "allergic", "allergy hai", "allergies", "الرجی")
    )
    if allergy_disclosed:
        for term, allergen in allergy_terms.items():
            if term in msg_lower and allergen not in allergies:
                allergies.append(allergen)
    readback_notes = []
    if allergies:
        if urdu_mode:
            readback_notes.append("الرجی نوٹ کر لی گئی ہے: " + ", ".join(allergies) + "۔")
        else:
            readback_notes.append("Allergy noted: " + ", ".join(allergies) + ".")
    phone = (state.get("customer") or {}).get("phone")
    if phone:
        if urdu_mode:
            readback_notes.append(f"آپ کا فون نمبر {phone} محفوظ ہے۔")
        else:
            readback_notes.append(f"I have your phone as {phone}.")
    readback_suffix = (" " + " ".join(readback_notes)) if readback_notes else ""

    # Handle 'do' ambiguity if user says "deal do" or similar, or treat 'do' as 2 if followed by item
    qty = 1 if pickup_request else _extract_qty(msg_lower, allow_do=("deal" not in msg_lower))

    # Search menu for matching items mentioned in message
    menu_items_list = db.query(MenuItemModel).all()
    menu_dict = {m.id: {"id": m.id, "name": m.name, "price": m.price, "type": m.type, "modifiers": m.modifiers, "slots": m.slots, "allergens": m.allergens or [], "prep_time_minutes": m.prep_time_minutes} for m in menu_items_list}

    has_drink_brand = bool(re.search(r"pepsi|coke|7up|seven|پیپسی|کوک|سیون", msg_lower))
    asks_about_drinks = bool(
        re.search(r"بوتل|bottle|drink|cold drink|مشروب|کون سی بوتل|کون سی ڈرنک", msg_lower)
    )
    if asks_about_drinks and not has_drink_brand:
        drinks = [m for m in menu_items_list if m.id.endswith("_345ml")]
        if drinks:
            parts = "، ".join(f"{d.name} (Rs {d.price:,})" for d in drinks)
            reply = (
                f"دستیاب ڈرنکس: {parts}۔ آپ کون سی شامل کروائیں گے؟"
                if urdu_mode
                else f"Available drinks: {parts}. Which should I add?"
            )
            return {
                "cart": cart,
                "needs_confirmation": bool(cart.get("items")),
                "reply_text": reply,
                "pending_item": "deal_drink",
            }

    # Short drink-only reply (e.g. "پیپسی" during confirmation) — add without re-running confirm.
    drink_id = _drink_id_from_message(msg_lower)
    pending_drink = state.get("pending_item") == "deal_drink"
    short_drink_turn = drink_id and (pending_drink or len(user_message.strip()) <= 24)
    if short_drink_turn and not re.search(
        r"biryani|بریانی|karahi|کڑاہی|کڑاہ|naan|نان|deal|ڈیل",
        msg_lower,
    ):
        row = next((m for m in menu_items_list if m.id == drink_id), None)
        if row:
            cart = add_to_cart(
                cart,
                item_id=row.id,
                name=row.name,
                unit_price=row.price,
                qty=qty if qty > 0 else 1,
                menu_items_dict=menu_dict,
                allergies=allergies,
            )
            cart = calculate_total(cart, db)
            eta = estimate_eta(cart.get("items", []), db)
            line = f"{qty if qty > 0 else 1} x {row.name}"
            if urdu_mode:
                reply = (
                    f"{line} کارٹ میں شامل کر دیا۔ کل Rs {cart['total']:,} ہے، تقریباً {eta} منٹ۔"
                    f"{readback_suffix} کیا آرڈر کنفرم کر دوں؟"
                )
            else:
                reply = (
                    f"Added {line}. Total is Rs {cart['total']:,}, about {eta} minutes."
                    f"{readback_suffix} Shall I confirm the order?"
                )
            return {
                "cart": cart,
                "needs_confirmation": True,
                "eta_minutes": eta,
                "reply_text": reply,
                "pending_item": None,
                "allergies": allergies,
            }

    # Scope group-order edits to the explicitly named person.
    person_match = re.search(r"\bperson\s*(\d+)\b", msg_lower)
    if person_match and re.search(r"\b(no|without|remove|kam|bina)\s+mayo\b", msg_lower):
        person_label = f"Person {person_match.group(1)}"
        person_lines = [(i, line) for i, line in enumerate(cart.get("items", []))
                        if (line.get("person_label") or "").lower() == person_label.lower()]
        mentioned_lines = [(i, line) for i, line in person_lines
                           if any(token in msg_lower for token in re.findall(r"[a-z0-9]+", (line.get("name", "") + " " + line.get("item_id", "")).lower())
                                  if len(token) > 2)]
        candidates = mentioned_lines if mentioned_lines else person_lines
        target = candidates[0][0] if len(candidates) == 1 else None
        if target is not None:
            modifiers = dict(cart["items"][target].get("modifiers") or {})
            modifiers["mayo"] = "no_mayo"
            cart = update_cart(cart, item_index=target, modifiers=modifiers, menu_items_dict=menu_dict, allergies=allergies)
            cart = calculate_total(cart, db)
            eta = estimate_eta(cart.get("items", []), db)
            return {"cart": cart, "needs_confirmation": True, "eta_minutes": eta,
                    "reply_text": f"Updated {person_label}'s line to no mayo. Total is Rs {cart['total']:,}, about {eta} minutes.{readback_suffix} Shall I confirm?"}
        return {"cart": cart, "needs_confirmation": False,
                "reply_text": f"Which {person_label} item should I change to no mayo?"}

    # Resolve pending ambiguous biryani or karahi before fresh matching
    pending_item = state.get("pending_item")
    pending_qty = state.get("pending_qty")
    matched_item = None
    if pending_item == "biryani":
        if any(x in msg_lower for x in ("chicken", "چکن")):
            matched_item = next((row for row in menu_items_list if row.id == "chicken_biryani"), None)
        elif any(x in msg_lower for x in ("beef", "بیف")):
            matched_item = next((row for row in menu_items_list if row.id == "beef_biryani"), None)
        if matched_item and pending_qty and qty == 1:
            qty = pending_qty
    elif pending_item == "karahi":
        size_match = None
        if any(x in msg_lower for x in ("half", "aadhi", "آدھی", "ہاف")):
            size_match = "chicken_karahi_half"
        elif any(x in msg_lower for x in ("full", "poori", "پوری", "فل")):
            size_match = "chicken_karahi_full"
        matched_item = next((row for row in menu_items_list if row.id == size_match), None)
        if matched_item and pending_qty and qty == 1:
            qty = pending_qty

    # Check if customer said bare "biryani" / "بریانی" without chicken/beef or deal_2
    has_generic_biryani = bool(re.search(r"بریانی|\bbiryani\b", msg_lower))
    has_biryani_variant = any(k in msg_lower for k in ("chicken", "beef", "چکن", "بیف", "deal 2", "deal do", "ڈیل 2"))
    if matched_item is None and has_generic_biryani and not has_biryani_variant and not pickup_request:
        clarify_biryani = (
            "چکن بریانی چاہیے یا بیف بریانی؟"
            if urdu_mode
            else "Chicken biryani chahiye ya beef biryani?"
        )
        return {
            "reply_text": clarify_biryani,
            "cart": cart,
            "needs_confirmation": False,
            "clarification_count": state.get("clarification_count", 0) + 1,
            "pending_item": "biryani",
            "pending_qty": qty,
            "eta_minutes": estimate_eta(cart.get("items", []), db) if cart.get("items") else None,
            "sold_out_item_id": None,
            "allergies": allergies,
        }

    if matched_item is None:
        # Match longest/most-specific menu term first
        best_match: tuple[int, MenuItemModel] | None = None
        for m in menu_items_list:
            terms = [m.id, m.name, *(m.aliases or [])]
            for term in terms:
                if term and term.lower() in msg_lower:
                    if best_match is None or len(term) > best_match[0]:
                        best_match = (len(term), m)
        if best_match is not None:
            matched_item = best_match[1]

    reply_text = ""
    needs_confirmation = False
    sold_out_item_id = None
    if re.search(r"\bdo\s+[\w -]+\s+do\b", msg_lower) and re.search(r"\bnaan\b", msg_lower):
        return {"reply_text": "Do naan se murad 2 naan hain ya aap naan de rahe hain? / Please clarify the quantity.",
                "cart": cart, "needs_confirmation": False,
                "clarification_count": state.get("clarification_count", 0) + 1}

    # Do not silently substitute a different meat or bottle size.
    if re.search(r"mutton|مٹن|بکرے", msg_lower) and re.search(r"karahi|karhai|کڑاہی", msg_lower):
        if not any("mutton" in row.name.lower() for row in menu_items_list):
            return {"cart": cart, "needs_confirmation": False,
                    "reply_text": "Mutton karahi is not on our menu. Would you like chicken karahi instead?"}
    if re.search(r"(?:7\s*up|seven up|pepsi|coke|سیون اپ|پیپسی|کوک)", msg_lower) and re.search(r"(?:1[.]5|1[.]25|2|ڈیڑھ|دو)\s*(?:l(?:itre|iter)?\b|لیٹر)|(?:1500|1250|2000)\s*ml", msg_lower):
        return {"cart": cart, "needs_confirmation": False,
                "reply_text": "That bottle size is not on our current menu. Would you like a 345ml drink instead?"}
    # Normalize only known menu expressions; preserve all other utterance text.
    selected_mentions = find_menu_mentions(msg_lower, menu_items_list)
    if re.search(r"karahi|karhai|کڑاہی", msg_lower) and not any("karahi" in hit[2].id for hit in selected_mentions) and not pending_item:
        return {"cart": cart, "needs_confirmation": False,
                "reply_text": "Which karahi size would you like: half or full? Please repeat the other items too."}
    if pickup_request and not cart.get("items"):
        hour_match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(?:baje|o'clock)?\b", msg_lower)
        if hour_match:
            _, _, proposed_time, _ = normalize_reservation_time(msg_lower, hour_match.group(0))
            proposed_dt = datetime.fromisoformat(proposed_time)
            seed_path = Path(__file__).resolve().parents[3] / "data" / "seed_menu.json"
            hours = json.loads(seed_path.read_text()).get("operating_hours", {"open": "11:00", "close": "23:00"})
            opening = proposed_dt.replace(hour=int(hours["open"].split(":")[0]), minute=int(hours["open"].split(":")[1]))
            closing = proposed_dt.replace(hour=int(hours["close"].split(":")[0]), minute=int(hours["close"].split(":")[1]))
            if not opening <= proposed_dt <= closing:
                return {"reply_text": "Pickup is available between 11:00 and 23:00. What time would you prefer?", "cart": cart, "needs_confirmation": False}
    if len(selected_mentions) == 1:
        start, _, matched_item = selected_mentions[0]
        if not pickup_request:
            qty = 1 if matched_item.type == "deal" else quantity_before(msg_lower[:start])

    if len(selected_mentions) > 1:
        updated = cart
        for index, (start, end, row) in enumerate(selected_mentions):
            prev_end = selected_mentions[index - 1][1] if index else 0
            next_start = selected_mentions[index + 1][0] if index + 1 < len(selected_mentions) else len(msg_lower)
            before = msg_lower[prev_end:start]
            before = re.sub(r"\bperson\s+\d+\b", " ", before)
            context = msg_lower if row.type == "deal" else msg_lower[start:next_start]
            item_qty = 1 if row.type == "deal" or pickup_request else quantity_before(before)
            if not row.available:
                unavailable_msg = (
                    f"معذرت، {row.name} اس وقت دستیاب نہیں ہے۔ کیا آپ کوئی اور ڈش دیکھنا چاہیں گے؟"
                    if urdu_mode
                    else f"Maazrat, {row.name} is waqt sold out hai. Kya aap koi aur dish dekhna chahein ge?"
                )
                return {"reply_text": unavailable_msg,
                        "cart": cart, "needs_confirmation": False, "sold_out_item_id": row.id}
            unsafe_allergens = {str(value).lower() for value in row.allergens or []} & {
                str(value).lower() for value in allergies
            }
            if unsafe_allergens:
                allergy_msg = (
                    f"معذرت، میں {row.name} شامل نہیں کر سکتا کیونکہ اس میں آپ کی بتائی ہوئی الرجی شامل ہے۔"
                    if urdu_mode
                    else f"I can’t add {row.name} because it contains an allergen you mentioned."
                )
                return {"reply_text": allergy_msg,
                        "cart": cart, "needs_confirmation": False, "sold_out_item_id": row.id,
                        "substitution_reason": "allergy", "pending_item": row.name,
                        "allergies": allergies}
            modifiers = {}
            spice = _extract_spice(context)
            if spice:
                modifiers["spice_level"] = spice
            selections = {}
            if row.type == "deal":
                if "pepsi" in context or "پیپسی" in context or "پپسی" in context:
                    selections["drink"] = "pepsi_345ml"
                elif "coke" in context or "کوک" in context:
                    selections["drink"] = "coke_345ml"
                elif "7up" in context or "seven up" in context or "سیون اپ" in context:
                    selections["drink"] = "sevenup_345ml"
                else:
                    drink_ask = (
                        "ڈیل 2 میں کون سی ڈرنک چاہیے؟ پیپسی، کوک، یا سیون اپ؟"
                        if urdu_mode
                        else "Deal 2 mein drink kaunsi chahiye? Pepsi, Coke, ya 7Up?"
                    )
                    return {"reply_text": drink_ask, "cart": cart, "needs_confirmation": False}
                selections["main"] = "beef_biryani" if ("beef" in context or "بیف" in context) else "chicken_biryani"
            person_matches = list(re.finditer(r"person\s+(\d+)", msg_lower[:start]))
            person = person_matches[-1] if person_matches else None
            updated = add_to_cart(updated, row.id, row.name, row.price, qty=item_qty,
                                  modifiers=modifiers, selections=selections,
                                  person_label=f"Person {person.group(1)}" if person else None,
                                  menu_items_dict=menu_dict, allergies=allergies)
            tool_eval = updated.get("evaluation", {})
            if tool_eval and tool_eval.get("passed") is not True:
                errors = tool_eval.get("errors", [])
                limited = any("exceeds" in error.lower() or "50,000" in error for error in errors)
                allergy_error = any("allergy alert" in error.lower() for error in errors)
                return {"cart": cart, "needs_confirmation": False,
                        "handoff": limited, "handoff_reason": "cart_limit" if limited else None,
                        "sold_out_item_id": row.id if allergy_error else None,
                        "substitution_reason": "allergy" if allergy_error else None,
                        "pending_item": row.name if allergy_error else None,
                        "reply_text": ("This order needs staff confirmation because it exceeds an ordering limit."
                                       if limited else "I can't add this item because it contains an allergen you mentioned."
                                       if allergy_error else "A required choice is missing. Please clarify it before I add this item.")}
        updated = calculate_total(updated, db)
        eta = estimate_eta(updated.get("items", []), db)
        readback = ", ".join(f"{line['qty']} {line['name']}" for line in updated.get("items", []))
        multi_reply = (
            f"{readback} کارٹ میں شامل کر دیا گیا ہے۔ ٹیکس سمیت کل بل {updated.get('total', 0):,} روپے ہے، تیاری میں تقریباً {eta} منٹ لگیں گے۔{readback_suffix} کیا میں آرڈر کنفرم کر دوں؟"
            if urdu_mode
            else f"Added {readback}. Total is Rs {updated.get('total', 0):,} including tax, about {eta} minutes.{readback_suffix} Shall I confirm this order?"
        )
        return {"cart": updated, "needs_confirmation": bool(updated.get("items")), "eta_minutes": eta,
                "pending_item": None, "sold_out_item_id": None, "substitution_reason": None,
                "reply_text": multi_reply}

    if cart.get("items") and pickup_request:
        hour_match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(?:baje|o'clock)?\b", msg_lower)
        if hour_match:
            time_text = hour_match.group(0)
            _, _, scheduled_for, _ = normalize_reservation_time(msg_lower, time_text)
            scheduled_dt = datetime.fromisoformat(scheduled_for)
            seed_path = Path(__file__).resolve().parents[3] / "data" / "seed_menu.json"
            hours = json.loads(seed_path.read_text()).get("operating_hours", {"open": "11:00", "close": "23:00"})
            open_at = scheduled_dt.replace(hour=int(hours["open"].split(":")[0]), minute=int(hours["open"].split(":")[1]))
            close_at = scheduled_dt.replace(hour=int(hours["close"].split(":")[0]), minute=int(hours["close"].split(":")[1]))
            if not open_at <= scheduled_dt <= close_at:
                return {"reply_text": "Pickup is available between 11:00 and 23:00. What time would you prefer?", "cart": cart, "needs_confirmation": False}
            unavailable = [line.get("name", line["item_id"]) for line in cart.get("items", [])
                           if not (next((m.available for m in menu_items_list if m.id == line["item_id"]), False))]
            ingredient_rows = {row.ingredient_id: row for row in db.query(IngredientModel).all()}
            for line in cart.get("items", []):
                recipe_rows = db.query(RecipeModel).filter(RecipeModel.item_id == line["item_id"]).all()
                for recipe in recipe_rows:
                    ingredient = ingredient_rows.get(recipe.ingredient_id)
                    if ingredient and ingredient.expiry_date:
                        try:
                            if datetime.fromisoformat(ingredient.expiry_date).date() < scheduled_dt.date():
                                unavailable.append(line.get("name", line["item_id"]))
                        except ValueError:
                            pass
            if unavailable:
                return {"reply_text": f"{', '.join(unavailable)} is not available for that pickup.", "cart": cart, "needs_confirmation": False}
            eta = estimate_eta(cart.get("items", []), db) if cart.get("items") else 25
            pickup_code = f"{uuid4().int % 10000:04d}"
            start_preparing_at = (scheduled_dt - timedelta(minutes=eta)).isoformat()
            scheduled_items = ", ".join(f"{i.get('qty', 1)} {i.get('name', i['item_id'])}" for i in cart.get("items", []))
            return {"cart": calculate_total(cart, db), "order_type": "pickup", "scheduled_for": scheduled_for,
                    "pickup_code": pickup_code, "start_preparing_at": start_preparing_at,
                    "eta_minutes": eta, "needs_confirmation": bool(cart.get("items")),
                    "reply_text": f"Pickup read-back: {scheduled_items}. Pickup {scheduled_dt.strftime('%A, %B %d at %I:%M %p')}, code {pickup_code}. Total Rs {cart.get('total', 0):,}; preparation starts around {start_preparing_at[11:16]}.{readback_suffix} Shall I confirm?"}

    if qty > 20:
        return {"reply_text": "This quantity is above the self-service limit. I am asking staff to confirm it.",
                "cart": cart, "needs_confirmation": False, "handoff": True,
                "handoff_reason": "quantity_limit", "evaluation": {"passed": False, "mismatches": ["quantity_limit"]}}

    if matched_item:
        recipe_rows = db.query(RecipeModel).filter(RecipeModel.item_id == matched_item.id).all()
        if not recipe_rows and matched_item.recipe:
            recipe_rows = matched_item.recipe
        stock_short = False
        for recipe in recipe_rows:
            ingredient_id = recipe.ingredient_id if hasattr(recipe, "ingredient_id") else recipe.get("ingredient_id")
            required = recipe.qty if hasattr(recipe, "qty") else recipe.get("qty", 0)
            ingredient = db.query(IngredientModel).filter(IngredientModel.ingredient_id == ingredient_id).first()
            if ingredient and ingredient.stock < float(required) * qty:
                stock_short = True
                _block_dishes(db, ingredient, "out_of_stock")
                break
        if stock_short:
            matched_item.available = False
            db.flush()
        if not matched_item.available:
            sold_out_item_id = matched_item.id
            reply_text = (
                f"معذرت، {matched_item.name} اس وقت دستیاب نہیں ہے۔ کیا آپ کوئی اور ڈش دیکھنا چاہیں گے؟"
                if urdu_mode
                else f"Maazrat, {matched_item.name} is waqt sold out hai. Kya aap koi aur dish dekhna chahein ge?"
            )
        elif {str(value).lower() for value in matched_item.allergens or []} & {
            str(value).lower() for value in allergies
        }:
            reply_text = (
                f"معذرت، میں {matched_item.name} شامل نہیں کر سکتا کیونکہ اس میں آپ کی بتائی ہوئی الرجی شامل ہے۔ براہ کرم کوئی اور ڈش منتخب کریں۔"
                if urdu_mode
                else (
                    f"I can't add {matched_item.name} because it contains an allergen you mentioned. "
                    "Please choose a different item."
                )
            )
            return {
                "reply_text": reply_text,
                "cart": cart,
                "needs_confirmation": False,
                "eta_minutes": estimate_eta(cart.get("items", []), db) if cart.get("items") else None,
                "sold_out_item_id": matched_item.id,
                "substitution_reason": "allergy",
                "pending_item": matched_item.name,
                "allergies": allergies,
                "evaluation": {
                    "passed": False,
                    "mismatches": [f"allergy_block:{matched_item.id}"],
                },
            }
        else:
            # Determine modifiers if requested
            modifiers = {}
            spice = _extract_spice(msg_lower)
            if spice:
                modifiers["spice_level"] = spice

            selections = {}
            if matched_item.type == "deal":
                # Check deal selections e.g. Pepsi instead of 7up
                if "pepsi" in msg_lower or "پیپسی" in msg_lower or "پپسی" in msg_lower:
                    selections["drink"] = "pepsi_345ml"
                elif "coke" in msg_lower or "کوک" in msg_lower:
                    selections["drink"] = "coke_345ml"
                elif "7up" in msg_lower or "seven up" in msg_lower or "سیون اپ" in msg_lower:
                    selections["drink"] = "sevenup_345ml"
                else:
                    drink_ask = (
                        "ڈیل 2 میں کون سی ڈرنک چاہیے؟ پیپسی، کوک، یا سیون اپ؟"
                        if urdu_mode
                        else "Deal 2 mein drink kaunsi chahiye? Pepsi, Coke, ya 7Up?"
                    )
                    return {"reply_text": drink_ask,
                            "cart": cart, "needs_confirmation": False,
                            "clarification_count": state.get("clarification_count", 0) + 1}

                if "beef" in msg_lower or "بیف" in msg_lower:
                    selections["main"] = "beef_biryani"
                else:
                    selections["main"] = "chicken_biryani"

            # Add to cart via tool
            split_one_spicy = qty > 1 and re.search(r"\b(ek|aik|one)\s+(spicy|tez mirch)\b", msg_lower)
            if split_one_spicy:
                cart = add_to_cart(
                    cart, matched_item.id, matched_item.name, matched_item.price,
                    qty=qty - 1, modifiers={}, selections=selections,
                    person_label=None, menu_items_dict=menu_dict, allergies=allergies,
                )
                spicy_modifiers = {**modifiers, "spice_level": "spicy"}
                cart = add_to_cart(
                    cart, matched_item.id, matched_item.name, matched_item.price,
                    qty=1, modifiers=spicy_modifiers, selections=selections,
                    person_label=None, menu_items_dict=menu_dict, allergies=allergies,
                )
            else:
                person_label = f"Person {person_match.group(1)}" if person_match else None
                cart = add_to_cart(
                    cart=cart,
                    item_id=matched_item.id,
                    name=matched_item.name,
                    unit_price=matched_item.price,
                    qty=qty,
                    modifiers=modifiers,
                    selections=selections,
                    person_label=person_label,
                    menu_items_dict=menu_dict,
                    allergies=allergies,
                )
            tool_eval = cart.get("evaluation", {})
            if tool_eval and tool_eval.get("passed") is not True:
                errors = tool_eval.get("errors", [])
                limited = any("exceeds" in error.lower() or "50,000" in error for error in errors)
                allergy_error = any("allergy alert" in error.lower() for error in errors)
                return {"cart": state.get("cart", cart), "needs_confirmation": False,
                        "handoff": limited, "handoff_reason": "cart_limit" if limited else None,
                        "sold_out_item_id": matched_item.id if allergy_error else None,
                        "substitution_reason": "allergy" if allergy_error else None,
                        "pending_item": matched_item.name if allergy_error else None,
                        "reply_text": ("This order needs staff confirmation because it exceeds an ordering limit."
                                       if limited else "I can't add this item because it contains an allergen you mentioned."
                                       if allergy_error else "A required choice is missing. Please clarify it before I add this item.")}
            cart = calculate_total(cart, db)

            eta = estimate_eta(cart.get("items", []), db)

            names_qty_str = ", ".join([
                f"{i['qty']} {i['name']}" + (
                    f" ({i['modifiers']['spice_level']})"
                    if (i.get("modifiers") or {}).get("spice_level") else ""
                )
                for i in cart.get("items", [])
            ])
            reply_text = (
                f"{names_qty_str} کارٹ میں شامل کر دیا گیا ہے۔ ٹیکس سمیت کل بل {cart['total']:,} روپے ہے، تیاری میں تقریباً {eta} منٹ لگیں گے۔{readback_suffix} کیا میں آرڈر کنفرم کر دوں؟"
                if urdu_mode
                else f"Added {names_qty_str}. Total is Rs {cart['total']:,} including tax, about {eta} minutes.{readback_suffix} Shall I confirm this order?"
            )
            needs_confirmation = True
    else:
        if any(term in msg_lower for term in ("karahi", "karhai", "کڑاہی")) and not any(
            size in msg_lower for size in ("half", "full", "aadhi", "poori", "آدھی", "پوری", "ہاف", "فل")
        ):
            reply_text = (
                "ہاف کڑاہی چاہیے یا فل کڑاہی؟"
                if urdu_mode
                else "Karahi half ya full? / Half karahi or full karahi?"
            )
            return {
                "reply_text": reply_text,
                "cart": cart,
                "needs_confirmation": False,
                "clarification_count": state.get("clarification_count", 0) + 1,
                "pending_item": "karahi",
                "pending_qty": qty,
                "eta_minutes": estimate_eta(cart.get("items", []), db) if cart.get("items") else None,
                "sold_out_item_id": None,
                "allergies": allergies,
            }
        elif allergy_disclosed:
            reply_text = (
                "میں نے آپ کی الرجی نوٹ کر لی ہے۔ آپ کیا آرڈر کرنا چاہیں گے؟"
                if urdu_mode
                else "I have noted your allergy. What would you like to order?"
            )
        else:
            llm_result = _extract_order_with_llm(user_message, menu_items_list)
            if llm_result and llm_result.get("action") == "clarify" and llm_result.get("clarification_urdu"):
                return {
                    "reply_text": llm_result["clarification_urdu"],
                    "cart": cart,
                    "needs_confirmation": False,
                    "clarification_count": state.get("clarification_count", 0) + 1,
                    "pending_qty": qty,
                    "allergies": allergies,
                }
            if llm_result and llm_result.get("action") == "add" and llm_result.get("items"):
                updated = cart
                added_any = False
                for entry in llm_result["items"]:
                    item_id = entry.get("item_id")
                    row = next((m for m in menu_items_list if m.id == item_id), None)
                    if row is None:
                        continue
                    item_qty = max(1, int(entry.get("qty") or 1))
                    if item_qty > 20:
                        return {
                            "reply_text": "یہ مقدار خودکار حد سے زیادہ ہے۔ میں اسٹاف سے تصدیق کروا رہا ہوں۔" if urdu_mode else "This quantity is above the self-service limit. I am asking staff to confirm it.",
                            "cart": cart, "needs_confirmation": False, "handoff": True,
                            "handoff_reason": "quantity_limit",
                        }
                    if not row.available:
                        return {
                            "reply_text": f"معذرت، {row.name} اس وقت دستیاب نہیں ہے۔" if urdu_mode else f"Maazrat, {row.name} is waqt sold out hai.",
                            "cart": updated, "needs_confirmation": False, "sold_out_item_id": row.id,
                        }
                    modifiers = {"spice_level": entry["spice_level"]} if entry.get("spice_level") else {}
                    selections = {}
                    if row.type == "deal":
                        drink = entry.get("drink")
                        if not drink:
                            return {
                                "reply_text": "ڈیل 2 میں کون سی ڈرنک چاہیے؟ پیپسی، کوک، یا سیون اپ؟" if urdu_mode else "Deal 2 mein drink kaunsi chahiye? Pepsi, Coke, ya 7Up?",
                                "cart": cart, "needs_confirmation": False,
                            }
                        selections["drink"] = drink
                        selections["main"] = entry.get("main") or "chicken_biryani"
                    updated = add_to_cart(
                        updated, row.id, row.name, row.price,
                        qty=item_qty, modifiers=modifiers, selections=selections,
                        person_label=None, menu_items_dict=menu_dict, allergies=allergies,
                    )
                    added_any = True
                if added_any and (updated.get("evaluation") or {}).get("passed") is True:
                    updated = calculate_total(updated, db)
                    eta = estimate_eta(updated.get("items", []), db)
                    readback = ", ".join(f"{line['qty']} {line['name']}" for line in updated.get("items", []))
                    return {
                        "cart": updated,
                        "needs_confirmation": True,
                        "eta_minutes": eta,
                        "pending_item": None,
                        "pending_qty": None,
                        "allergies": allergies,
                        "reply_text": (
                            f"{readback} کارٹ میں شامل کر دیا گیا ہے۔ ٹیکس سمیت کل بل {updated.get('total', 0):,} روپے ہے، تیاری میں تقریباً {eta} منٹ لگیں گے۔{readback_suffix} کیا میں آرڈر کنفرم کر دوں؟"
                            if urdu_mode
                            else f"Added {readback}. Total is Rs {updated.get('total', 0):,} including tax, about {eta} minutes.{readback_suffix} Shall I confirm this order?"
                        ),
                    }

            count = state.get("clarification_count", 0) + 1
            if count >= 2:
                handoff_msg = (
                    "معذرت، دو بار پوچھنے کے بعد بھی ڈش واضح نہیں ہو سکی۔ میں آپ کی بات چیت اور کارٹ اسٹاف کے حوالے کر رہا ہوں۔"
                    if urdu_mode
                    else "I could not identify the item after two clarifications. I am connecting staff with the conversation and cart."
                )
                return {"reply_text": handoff_msg,
                        "cart": cart, "needs_confirmation": False, "clarification_count": count,
                        "handoff": True, "handoff_reason": "repeated_clarification"}
            reply_text = (
                "معذرت، میں آپ کا آرڈر سمجھ نہیں سکا۔ براہ کرم ڈش کا نام اور مقدار واضح بتا دیں۔"
                if urdu_mode
                else "Main aapka order samajh nahi saka. Bara-e-karwani dish ka naam batayein."
            )
            return {"reply_text": reply_text, "cart": cart, "needs_confirmation": False,
                    "clarification_count": count}

    if needs_confirmation and pickup_request:
        hour_match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(?:baje|o'clock)?\b", msg_lower)
        if hour_match:
            _, _, scheduled_for, _ = normalize_reservation_time(msg_lower, hour_match.group(0))
            scheduled_dt = datetime.fromisoformat(scheduled_for)
            seed_path = Path(__file__).resolve().parents[3] / "data" / "seed_menu.json"
            hours = json.loads(seed_path.read_text()).get("operating_hours", {"open": "11:00", "close": "23:00"})
            opening = scheduled_dt.replace(hour=int(hours["open"].split(":")[0]), minute=int(hours["open"].split(":")[1]))
            closing = scheduled_dt.replace(hour=int(hours["close"].split(":")[0]), minute=int(hours["close"].split(":")[1]))
            if not opening <= scheduled_dt <= closing:
                return {"reply_text": "Pickup is available between 11:00 and 23:00. What time would you prefer?", "cart": cart, "needs_confirmation": False}
            unavailable = []
            ingredient_rows = {row.ingredient_id: row for row in db.query(IngredientModel).all()}
            for line in cart.get("items", []):
                menu_row = next((m for m in menu_items_list if m.id == line["item_id"]), None)
                if not menu_row or not menu_row.available:
                    unavailable.append(line.get("name", line["item_id"]))
                    continue
                for recipe in db.query(RecipeModel).filter(RecipeModel.item_id == line["item_id"]).all():
                    ingredient = ingredient_rows.get(recipe.ingredient_id)
                    if ingredient and ingredient.expiry_date:
                        try:
                            if datetime.fromisoformat(ingredient.expiry_date).date() < scheduled_dt.date():
                                unavailable.append(line.get("name", line["item_id"]))
                                break
                        except ValueError:
                            pass
            if unavailable:
                return {"reply_text": f"{', '.join(unavailable)} is not available for that pickup.", "cart": cart, "needs_confirmation": False}
            eta = estimate_eta(cart.get("items", []), db)
            code = f"{uuid4().int % 10000:04d}"
            prep_at = (scheduled_dt - timedelta(minutes=eta)).isoformat()
            cart = calculate_total(cart, db)
            items_readback = ", ".join(f"{i.get('qty', 1)} {i.get('name', i['item_id'])}" for i in cart.get("items", []))
            return {"cart": cart, "order_type": "pickup", "scheduled_for": scheduled_for,
                    "pickup_code": code, "start_preparing_at": prep_at,
                    "eta_minutes": eta, "needs_confirmation": True,
                    "reply_text": f"Pickup read-back: {items_readback}. Pickup {scheduled_dt.strftime('%A, %B %d at %I:%M %p')}, code {code}. Total Rs {cart.get('total', 0):,}, about {eta} minutes.{readback_suffix} Shall I confirm?"}

    return {
        "reply_text": reply_text,
        "cart": cart,
        "needs_confirmation": needs_confirmation,
        "eta_minutes": estimate_eta(cart.get("items", []), db) if cart.get("items") else None,
        "sold_out_item_id": sold_out_item_id,
        "pending_item": None if matched_item else state.get("pending_item"),
        "pending_qty": None if matched_item else state.get("pending_qty"),
        "allergies": allergies,
    }

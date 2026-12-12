from sqlalchemy.orm import Session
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
import re

def order_node(state: DastarkhwanAgentState, db: Session) -> dict:
    """
    Order node that processes user message, resolves 'do' ambiguity (2 vs give),
    searches menu items via tools, updates cart using authoritative DB prices,
    and constructs response reply text with zero hallucinated numbers.
    """
    user_message = state.get("reply_text", "")
    msg_lower = user_message.lower()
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
    }
    allergies = list(state.get("allergies", []))
    allergy_disclosed = any(
        term in msg_lower for term in ("allergy", "allergic", "allergy hai", "allergies")
    )
    if allergy_disclosed:
        for term, allergen in allergy_terms.items():
            if term in msg_lower and allergen not in allergies:
                allergies.append(allergen)
    readback_notes = []
    if allergies:
        readback_notes.append("Allergy noted: " + ", ".join(allergies) + ".")
    phone = (state.get("customer") or {}).get("phone")
    if phone:
        readback_notes.append(f"I have your phone as {phone}.")
    readback_suffix = (" " + " ".join(readback_notes)) if readback_notes else ""

    # Handle 'do' ambiguity if user says "deal do" or similar, or treat 'do' as 2 if followed by item
    qty = 1
    if pickup_request:
        qty = 1
    elif "deal" not in msg_lower:
        quantity_match = re.search(r"\b(\d+)\b", msg_lower)
        if quantity_match:
            qty = int(quantity_match.group(1))
        elif re.search(r"\b(do|two)\b", msg_lower):
            qty = 2
        elif re.search(r"\b(ek|aik|one)\b", msg_lower):
            qty = 1

    # Search menu for matching items mentioned in message
    menu_items_list = db.query(MenuItemModel).all()
    menu_dict = {m.id: {"id": m.id, "name": m.name, "price": m.price, "type": m.type, "modifiers": m.modifiers, "slots": m.slots, "allergens": m.allergens or [], "prep_time_minutes": m.prep_time_minutes} for m in menu_items_list}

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

    matched_item = None
    for m in menu_items_list:
        # Check name or aliases
        if m.id in msg_lower or m.name.lower() in msg_lower:
            matched_item = m
            break
        if m.aliases:
            for alias in m.aliases:
                if alias.lower() in msg_lower:
                    matched_item = m
                    break

    pending_item = state.get("pending_item")
    if pending_item and matched_item is None:
        size_text = msg_lower
        size_match = None
        if any(x in size_text for x in ("half", "aadhi", "آدھی")):
            size_match = "chicken_karahi_half"
        elif any(x in size_text for x in ("full", "poori", "پوری")):
            size_match = "chicken_karahi_full"
        matched_item = next((row for row in menu_items_list if row.id == size_match), None)

    reply_text = ""
    needs_confirmation = False
    sold_out_item_id = None
    if re.search(r"\bdo\s+[\w -]+\s+do\b", msg_lower) and re.search(r"\bnaan\b", msg_lower):
        return {"reply_text": "Do naan se murad 2 naan hain ya aap naan de rahe hain? / Please clarify the quantity.",
                "cart": cart, "needs_confirmation": False,
                "clarification_count": state.get("clarification_count", 0) + 1}

    # Resolve every distinct menu mention in the turn. Longest aliases win so
    # "beef biryani" is not mistaken for the generic "biryani" alias.
    mentions = []
    for row in menu_items_list:
        terms = [row.name, row.id.replace("_", " "), *(row.aliases or [])]
        if row.id.endswith("_full"):
            terms.append("full karahi")
        elif row.id.endswith("_half"):
            terms.append("half karahi")
        for term in sorted({t for t in terms if t}, key=len, reverse=True):
            match = re.search(re.escape(term), msg_lower, flags=re.IGNORECASE)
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
    if len(selected_mentions) > 1:
        updated = cart
        for index, (start, end, row) in enumerate(selected_mentions):
            prev_end = selected_mentions[index - 1][1] if index else 0
            next_start = selected_mentions[index + 1][0] if index + 1 < len(selected_mentions) else len(msg_lower)
            before = msg_lower[prev_end:start]
            before = re.sub(r"\bperson\s+\d+\b", " ", before)
            context = msg_lower if row.type == "deal" else msg_lower[start:next_start]
            qty_match = re.search(r"\b(\d+)\b", before)
            if qty_match:
                item_qty = int(qty_match.group(1))
            elif re.search(r"\b(ek|aik|one|ایک)\b", before):
                item_qty = 1
            elif re.search(r"\b(do|two|دو)\b", before):
                item_qty = 2
            else:
                item_qty = 1
            if not row.available:
                return {"reply_text": f"Maazrat, {row.name} is waqt sold out hai. Kya aap koi aur dish dekhna chahein ge?",
                        "cart": updated, "needs_confirmation": False, "sold_out_item_id": row.id}
            unsafe_allergens = {str(value).lower() for value in row.allergens or []} & {
                str(value).lower() for value in allergies
            }
            if unsafe_allergens:
                return {"reply_text": f"I can’t add {row.name} because it contains an allergen you mentioned.",
                        "cart": cart, "needs_confirmation": False, "sold_out_item_id": row.id,
                        "substitution_reason": "allergy", "pending_item": row.name,
                        "allergies": allergies}
            modifiers = {}
            if "mild" in context or "kam mirch" in context or "zyada spicy nahi" in context or "not spicy" in context:
                modifiers["spice_level"] = "mild"
            elif "spicy" in context or "tez mirch" in context:
                modifiers["spice_level"] = "spicy"
            elif "medium" in context:
                modifiers["spice_level"] = "medium"
            selections = {}
            if row.type == "deal":
                if "pepsi" in context:
                    selections["drink"] = "pepsi_345ml"
                elif "coke" in context:
                    selections["drink"] = "coke_345ml"
                elif "7up" in context:
                    selections["drink"] = "7up_345ml"
                else:
                    return {"reply_text": f"Deal 2 mein drink kaunsi chahiye? Pepsi, Coke, ya 7Up?", "cart": cart, "needs_confirmation": False}
                selections["main"] = "beef_biryani" if "beef" in context else "chicken_biryani"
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
        return {"cart": updated, "needs_confirmation": bool(updated.get("items")), "eta_minutes": eta,
                "reply_text": f"Added {readback}. Total is Rs {updated.get('total', 0):,} including tax, about {eta} minutes.{readback_suffix} Shall I confirm this order?"}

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
            reply_text = f"Maazrat, {matched_item.name} is waqt sold out hai. Kya aap koi aur dish dekhna chahein ge?"
        elif {str(value).lower() for value in matched_item.allergens or []} & {
            str(value).lower() for value in allergies
        }:
            reply_text = (
                f"I can't add {matched_item.name} because it contains an allergen you mentioned. "
                "Please choose a different item."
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
            if "medium" in msg_lower:
                modifiers["spice_level"] = "medium"
            elif "mild" in msg_lower or "kam mirch" in msg_lower or "zyada spicy nahi" in msg_lower:
                modifiers["spice_level"] = "mild"
            elif "spicy" in msg_lower or "tez mirch" in msg_lower:
                modifiers["spice_level"] = "spicy"

            selections = {}
            if matched_item.type == "deal":
                # Check deal selections e.g. Pepsi instead of 7up
                if "pepsi" in msg_lower:
                    selections["drink"] = "pepsi_345ml"
                elif "coke" in msg_lower:
                    selections["drink"] = "coke_345ml"
                else:
                    return {"reply_text": "Deal 2 mein drink kaunsi chahiye? Pepsi, Coke, ya 7Up?",
                            "cart": cart, "needs_confirmation": False,
                            "clarification_count": state.get("clarification_count", 0) + 1}

                if "beef" in msg_lower:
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
            reply_text = f"Added {names_qty_str}. Total is Rs {cart['total']:,} including tax, about {eta} minutes.{readback_suffix} Shall I confirm this order?"
            needs_confirmation = True
    else:
        if any(term in msg_lower for term in ("karahi", "karhai", "کڑاہی")) and not any(
            size in msg_lower for size in ("half", "full", "aadhi", "poori", "آدھی", "پوری")
        ):
            reply_text = "Karahi half ya full? / Half karahi or full karahi?"
            return {
                "reply_text": reply_text,
                "cart": cart,
                "needs_confirmation": False,
                "clarification_count": state.get("clarification_count", 0) + 1,
                "pending_item": "karahi",
                "eta_minutes": estimate_eta(cart.get("items", []), db) if cart.get("items") else None,
                "sold_out_item_id": None,
                "allergies": allergies,
            }
        elif allergy_disclosed:
            reply_text = "I have noted your allergy. What would you like to order?"
        else:
            count = state.get("clarification_count", 0) + 1
            if count >= 2:
                return {"reply_text": "I could not identify the item after two clarifications. I am connecting staff with the conversation and cart.",
                        "cart": cart, "needs_confirmation": False, "clarification_count": count,
                        "handoff": True, "handoff_reason": "repeated_clarification"}
            reply_text = "Main aapka order samajh nahi saka. Bara-e-karwani dish ka naam batayein."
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
        "allergies": allergies,
    }

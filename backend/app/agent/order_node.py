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
import re

def order_node(state: DastarkhwanAgentState, db: Session) -> dict:
    """
    Order node that processes user message, resolves 'do' ambiguity (2 vs give),
    searches menu items via tools, updates cart using authoritative DB prices,
    and constructs response reply text with zero hallucinated numbers.
    """
    user_message = state.get("reply_text", "")
    msg_lower = user_message.lower()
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

    # Handle 'do' ambiguity if user says "deal do" or similar, or treat 'do' as 2 if followed by item
    qty = 1
    if "deal" not in msg_lower:
        quantity_match = re.search(r"\b(\d+)\b", msg_lower)
        if quantity_match:
            qty = int(quantity_match.group(1))
        elif re.search(r"\b(do|two)\b", msg_lower):
            qty = 2
        elif re.search(r"\b(ek|aik|one)\b", msg_lower):
            qty = 1

    # Search menu for matching items mentioned in message
    menu_items_list = db.query(MenuItemModel).all()
    menu_dict = {m.id: {"id": m.id, "name": m.name, "price": m.price, "type": m.type, "modifiers": m.modifiers, "slots": m.slots, "prep_time_minutes": m.prep_time_minutes} for m in menu_items_list}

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
            cart = update_cart(cart, item_index=target, modifiers=modifiers, menu_items_dict=menu_dict)
            cart = calculate_total(cart, db)
            eta = estimate_eta(cart.get("items", []), db)
            return {"cart": cart, "needs_confirmation": True, "eta_minutes": eta,
                    "reply_text": f"Updated {person_label}'s line to no mayo. Total is Rs {cart['total']:,}, about {eta} minutes. Shall I confirm?"}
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

    reply_text = ""
    needs_confirmation = False
    sold_out_item_id = None

    if cart.get("items") and re.search(r"\b(kal|tomorrow|parson)\b", msg_lower) and re.search(r"\b(pickup|pick up|baje|o'clock)\b", msg_lower):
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
                    "reply_text": f"Pickup read-back: {scheduled_items}. Pickup {scheduled_dt.strftime('%A, %B %d at %I:%M %p')}, code {pickup_code}. Total Rs {cart.get('total', 0):,}; preparation starts around {start_preparing_at[11:16]}. Shall I confirm?"}

    if matched_item:
        if not matched_item.available:
            sold_out_item_id = matched_item.id
            reply_text = f"Maazrat, {matched_item.name} is waqt sold out hai. Kya aap koi aur dish dekhna chahein ge?"
        elif any(allergen in allergies for allergen in (matched_item.allergens or [])):
            reply_text = (
                f"I can't add {matched_item.name} because it contains an allergen you mentioned. "
                "Please choose a different item."
            )
            return {
                "reply_text": reply_text,
                "cart": cart,
                "needs_confirmation": False,
                "eta_minutes": estimate_eta(cart.get("items", []), db) if cart.get("items") else None,
                "sold_out_item_id": None,
                "allergies": allergies,
                "evaluation": {
                    "passed": False,
                    "mismatches": [f"allergy_block:{matched_item.id}"],
                },
            }
        else:
            # Determine modifiers if requested
            modifiers = {}
            if "spicy" in msg_lower:
                modifiers["spice_level"] = "spicy"
            elif "mild" in msg_lower or "zyada spicy nahi" in msg_lower:
                modifiers["spice_level"] = "mild"
            elif "medium" in msg_lower:
                modifiers["spice_level"] = "medium"

            selections = {}
            if matched_item.type == "deal":
                # Check deal selections e.g. Pepsi instead of 7up
                if "pepsi" in msg_lower:
                    selections["drink"] = "pepsi_345ml"
                elif "coke" in msg_lower:
                    selections["drink"] = "coke_345ml"
                else:
                    selections["drink"] = "pepsi_345ml" # default slot choice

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
                    person_label=None, menu_items_dict=menu_dict,
                )
                spicy_modifiers = {**modifiers, "spice_level": "spicy"}
                cart = add_to_cart(
                    cart, matched_item.id, matched_item.name, matched_item.price,
                    qty=1, modifiers=spicy_modifiers, selections=selections,
                    person_label=None, menu_items_dict=menu_dict,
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
                    menu_items_dict=menu_dict
                )
            cart = calculate_total(cart, db)

            eta = estimate_eta(cart.get("items", []), db)

            names_qty_str = ", ".join([
                f"{i['qty']} {i['name']}" + (
                    f" ({i['modifiers']['spice_level']})"
                    if (i.get("modifiers") or {}).get("spice_level") else ""
                )
                for i in cart.get("items", [])
            ])
            reply_text = f"Added {names_qty_str}. Total is Rs {cart['total']:,} including tax, about {eta} minutes. Shall I confirm this order?"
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
                "eta_minutes": estimate_eta(cart.get("items", []), db) if cart.get("items") else None,
                "sold_out_item_id": None,
                "allergies": allergies,
            }
        elif allergy_disclosed:
            reply_text = "I have noted your allergy. What would you like to order?"
        else:
            reply_text = "Main aapka order samajh nahi saka. Bara-e-karwani dish ka naam batayein."

    if needs_confirmation and re.search(r"\b(kal|tomorrow|parson)\b", msg_lower) and re.search(r"\b(pickup|pick up|baje|o'clock)\b", msg_lower):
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
                    "reply_text": f"Pickup read-back: {items_readback}. Pickup {scheduled_dt.strftime('%A, %B %d at %I:%M %p')}, code {code}. Total Rs {cart.get('total', 0):,}, about {eta} minutes. Shall I confirm?"}

    return {
        "reply_text": reply_text,
        "cart": cart,
        "needs_confirmation": needs_confirmation,
        "eta_minutes": estimate_eta(cart.get("items", []), db) if cart.get("items") else None,
        "sold_out_item_id": sold_out_item_id,
        "allergies": allergies,
    }

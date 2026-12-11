from sqlalchemy.orm import Session
from app.agent.state import DastarkhwanAgentState
from app.tools.search_menu import search_menu
from app.tools.cart import add_to_cart
from app.tools.totals import calculate_total
from app.tools.eta import estimate_eta
from app.models import MenuItemModel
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
                cart = add_to_cart(
                    cart=cart,
                    item_id=matched_item.id,
                    name=matched_item.name,
                    unit_price=matched_item.price,
                    qty=qty,
                    modifiers=modifiers,
                    selections=selections,
                    person_label=None,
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

    return {
        "reply_text": reply_text,
        "cart": cart,
        "needs_confirmation": needs_confirmation,
        "eta_minutes": estimate_eta(cart.get("items", []), db) if cart.get("items") else None,
        "sold_out_item_id": sold_out_item_id,
        "allergies": allergies,
    }

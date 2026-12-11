from sqlalchemy.orm import Session
from app.agent.state import DastarkhwanAgentState
from app.tools.search_menu import search_menu
from app.tools.cart import add_to_cart
from app.tools.totals import calculate_total
from app.tools.eta import estimate_eta
from app.models import MenuItemModel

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

    # Handle 'do' ambiguity if user says "deal do" or similar, or treat 'do' as 2 if followed by item
    qty = 1
    if "do" in msg_lower or "2" in msg_lower:
        if "deal" not in msg_lower:
            # Could be quantity 2
            qty = 2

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

    if matched_item:
        if not matched_item.available:
            reply_text = f"Maazrat, {matched_item.name} is waqt sold out hai. Kya aap koi aur dish dekhna chahein ge?"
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

            names_qty_str = ", ".join([f"{i['qty']} {i['name']}" for i in cart.get("items", [])])
            reply_text = f"Added {names_qty_str}. Total is Rs {cart['total']:,} including tax, about {eta} minutes. Shall I confirm this order?"
            needs_confirmation = True
    else:
        reply_text = "Main aapka order samajh nahi saka. Bara-e-karwani dish ka naam batayein."

    return {
        "reply_text": reply_text,
        "cart": cart,
        "needs_confirmation": needs_confirmation,
        "eta_minutes": estimate_eta(cart.get("items", []), db) if cart.get("items") else None
    }

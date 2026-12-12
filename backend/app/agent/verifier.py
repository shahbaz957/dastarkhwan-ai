from sqlalchemy.orm import Session
from app.agent.state import DastarkhwanAgentState
from app.tools.validators import validate_cart
from app.models import MenuItemModel

def verifier_node(state: DastarkhwanAgentState, db: Session) -> dict:
    """
    Verifier node that checks cart correctness, allergy safety, and config completeness.
    Writes verification result (`passed`, `mismatches`) to state.
    """
    cart = state.get("cart", {"items": [], "subtotal": 0, "tax": 0, "total": 0})
    menu_items = {m.id: {"id": m.id, "name": m.name, "modifiers": m.modifiers, "type": m.type, "slots": m.slots, "allergens": m.allergens} for m in db.query(MenuItemModel).all()}

    # Run cart validation
    validation = validate_cart(cart, menu_items)

    # Check allergies if stored in state (e.g. peanuts, milk)
    allergies = {str(value).lower() for value in state.get("allergies", [])}
    mismatches = validation.get("mismatches", [])

    for item in cart.get("items", []):
        item_id = item.get("item_id")
        m_item = menu_items.get(item_id)
        if m_item and m_item.get("allergens"):
            for allergen in m_item["allergens"]:
                if str(allergen).lower() in allergies:
                    mismatches.append(f"Allergy alert: {m_item['name']} contains {allergen}.")
                    validation["passed"] = False

    validation["mismatches"] = mismatches

    return {
        "evaluation": validation,
        "cart": cart
    }

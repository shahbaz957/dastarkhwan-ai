from sqlalchemy.orm import Session
from app.models import MenuItemModel

def substitute_item(sold_out_item_id: str, db: Session, allergies: list = None) -> list[dict]:
    """
    Ranks same-category, available, allergy-safe alternatives by nearest price to the sold-out item.
    Returns up to 2 options.
    """
    if allergies is None:
        allergies = []

    sold_out_item = db.query(MenuItemModel).filter(MenuItemModel.id == sold_out_item_id).first()
    if not sold_out_item:
        return []

    candidates = db.query(MenuItemModel).filter(
        MenuItemModel.category == sold_out_item.category,
        MenuItemModel.id != sold_out_item_id,
        MenuItemModel.available == True
    ).all()

    safe_candidates = []
    for c in candidates:
        # Check allergy safety
        c_allergens = c.allergens or []
        blocked_allergens = {str(a).lower() for a in allergies}
        if any(str(a).lower() in blocked_allergens for a in c_allergens):
            continue

        # Calculate price difference
        price_diff = abs(c.price - sold_out_item.price)
        safe_candidates.append((price_diff, c))

    # Sort by nearest price difference
    safe_candidates.sort(key=lambda x: x[0])

    top_options = []
    for _, alt in safe_candidates[:2]:
        top_options.append({
            "id": alt.id,
            "name": alt.name,
            "price": alt.price,
            "category": alt.category
        })

    return top_options

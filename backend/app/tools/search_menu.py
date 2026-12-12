from sqlalchemy.orm import Session
from app.models import MenuItemModel

def search_menu(query: str, db: Session) -> list[dict]:
    """
    Searches menu items in the DB matching name or aliases (case-insensitive, including Urdu script/substrings).
    Returns a list of matching menu item dictionaries.
    """
    if not query:
        return []

    q = query.strip().lower()
    db_items = db.query(MenuItemModel).all()
    matched = []

    for item in db_items:
        name_lower = (item.name or "").lower()
        id_lower = (item.id or "").lower()

        # Check if query matches id, name, or any alias
        matched_flag = (q in id_lower) or (q in name_lower)

        if not matched_flag and item.aliases:
            for alias in item.aliases:
                if q in alias.lower():
                    matched_flag = True
                    break

        if matched_flag:
            item_dict = {
                "id": item.id,
                "name": item.name,
                "price": item.price,
                "category": item.category,
                "available": item.available,
                "allergens": item.allergens or [],
                "modifiers": item.modifiers or [],
                "type": item.type or "item",
                "aliases": item.aliases or [],
                "tags": item.tags or [],
                "prep_time_minutes": item.prep_time_minutes
            }
            if item.slots:
                item_dict["slots"] = item.slots
            matched.append(item_dict)

    return matched

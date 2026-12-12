from sqlalchemy.orm import Session
from app.models import MenuItemModel

def check_availability(item_id: str, db: Session) -> dict:
    """
    Checks availability of a menu item by ID.
    If available=True, returns status.
    If sold-out (available=False), returns closest available items in the same category.
    """
    item = db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first()
    if not item:
        return {"item_id": item_id, "available": False, "error": "Item not found", "alternatives": []}

    if item.available:
        return {
            "item_id": item.id,
            "name": item.name,
            "available": True,
            "alternatives": []
        }

    # Find alternative available items in the same category
    same_cat_items = db.query(MenuItemModel).filter(
        MenuItemModel.category == item.category,
        MenuItemModel.id != item.id,
        MenuItemModel.available == True
    ).all()

    alternatives = []
    for alt in same_cat_items:
        alternatives.append({
            "id": alt.id,
            "name": alt.name,
            "price": alt.price,
            "category": alt.category
        })

    return {
        "item_id": item.id,
        "name": item.name,
        "available": False,
        "alternatives": alternatives
    }

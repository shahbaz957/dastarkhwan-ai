import json
from pathlib import Path
import app.models  # Register every model before create_all, including inventory tables.
from app.db import SessionLocal, engine, Base
from app.models import MenuItemModel, IngredientModel, RecipeModel, InventoryAlertModel, OrderModel, OrderItemModel, ReservationModel, SessionModel, AgentTraceModel, PurchaseOrderModel, HandoffModel, FeedbackModel

def run_seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Load seed_menu.json
        seed_menu_path = Path(__file__).parent.parent.parent / "data" / "seed_menu.json"
        if seed_menu_path.exists():
            data = json.loads(seed_menu_path.read_text())
            items = data.get("items", [])
            for item_data in items:
                item_id = item_data["id"]
                recipe_data = item_data.pop("recipe", None)

                existing = db.query(MenuItemModel).filter(MenuItemModel.id == item_id).first()
                if existing:
                    existing.name = item_data.get("name", existing.name)
                    existing.price = item_data.get("price", existing.price)
                    existing.category = item_data.get("category", existing.category)
                    existing.available = item_data.get("available", existing.available)
                    existing.allergens = item_data.get("allergens", existing.allergens)
                    existing.modifiers = item_data.get("modifiers", existing.modifiers)
                    existing.type = item_data.get("type", existing.type)
                    existing.aliases = item_data.get("aliases", existing.aliases)
                    existing.tags = item_data.get("tags", existing.tags)
                    existing.prep_time_minutes = item_data.get("prep_time_minutes", existing.prep_time_minutes)
                    existing.slots = item_data.get("slots", existing.slots)
                    existing.recipe = recipe_data
                else:
                    new_item = MenuItemModel(
                        id=item_id,
                        name=item_data.get("name"),
                        price=item_data.get("price"),
                        category=item_data.get("category"),
                        available=item_data.get("available", True),
                        allergens=item_data.get("allergens", []),
                        modifiers=item_data.get("modifiers", []),
                        type=item_data.get("type", "item"),
                        aliases=item_data.get("aliases", []),
                        tags=item_data.get("tags", []),
                        prep_time_minutes=item_data.get("prep_time_minutes", 15),
                        recipe=recipe_data,
                        slots=item_data.get("slots", [])
                    )
                    db.add(new_item)

                # Also populate recipes table if recipe exists
                if recipe_data:
                    # Clear existing recipes for this item first to avoid duplicates on re-run
                    db.query(RecipeModel).filter(RecipeModel.item_id == item_id).delete()
                    for r in recipe_data:
                        new_recipe = RecipeModel(
                            item_id=item_id,
                            ingredient_id=r["ingredient_id"],
                            qty=r["qty"]
                        )
                        db.add(new_recipe)

        # Load admin_inventory.json for initial ingredients
        inventory_path = Path(__file__).parent.parent.parent / "contracts" / "fixtures" / "admin_inventory.json"
        if inventory_path.exists():
            inv_data = json.loads(inventory_path.read_text())
            for ing in inv_data.get("ingredients", []):
                ing_id = ing["ingredient_id"]
                existing_ing = db.query(IngredientModel).filter(IngredientModel.ingredient_id == ing_id).first()
                if existing_ing:
                    existing_ing.name = ing.get("name", existing_ing.name)
                    existing_ing.unit = ing.get("unit", existing_ing.unit)
                    existing_ing.stock = ing.get("stock", existing_ing.stock)
                    existing_ing.low_threshold = ing.get("low_threshold", existing_ing.low_threshold)
                    existing_ing.expiry_date = ing.get("expiry_date", existing_ing.expiry_date)
                    existing_ing.supplier = ing.get("supplier", existing_ing.supplier)
                else:
                    new_ing = IngredientModel(
                        ingredient_id=ing_id,
                        name=ing.get("name"),
                        unit=ing.get("unit"),
                        stock=ing.get("stock", 0.0),
                        low_threshold=ing.get("low_threshold", 0.0),
                        expiry_date=ing.get("expiry_date"),
                        supplier=ing.get("supplier")
                    )
                    db.add(new_ing)

        db.commit()
        print("Database seeded successfully!")
    except Exception as e:
        db.rollback()
        print(f"Error seeding database: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    run_seed()

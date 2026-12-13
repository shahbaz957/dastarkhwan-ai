from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from app.db import SessionLocal
from app.models import (
    IngredientModel, InventoryBlockModel, MenuItemModel, RecipeModel,
)

# Sample prices (PKR), recipes and aliases for the university demo.
# Recipe quantities use the ingredient's existing inventory unit.
NEW_ITEMS = [
    ("chicken_pulao", "Chicken Pulao", 480, "main", 20,
     ["chicken pulao", "chicken pilaf", "چکن پلاؤ"], [],
     {"chicken": 0.25, "rice": 0.3, "cooking_oil": 0.05}),
    ("beef_pulao", "Beef Pulao", 580, "main", 25,
     ["beef pulao", "beef pilaf", "بیف پلاؤ"], [],
     {"beef": 0.25, "rice": 0.3, "cooking_oil": 0.05}),
    ("chicken_malai_boti", "Chicken Malai Boti", 750, "bbq", 25,
     ["chicken malai boti", "malai boti", "ملائی بوٹی"], ["milk"],
     {"chicken": 0.3, "yogurt": 0.1, "cooking_oil": 0.03}),
    ("chicken_pakora", "Chicken Pakora", 500, "starter", 15,
     ["chicken pakora", "chicken pakore", "چکن پکوڑے"], ["gluten"],
     {"chicken": 0.2, "flour": 0.08, "cooking_oil": 0.08}),
    ("tandoori_roti", "Tandoori Roti", 40, "bread", 5,
     ["tandoori roti", "roti", "تندوری روٹی", "روٹی"], ["gluten"],
     {"flour": 0.1}),
    ("steamed_rice", "Steamed Rice", 250, "side", 10,
     ["steamed rice", "plain rice", "سادہ چاول"], [], {"rice": 0.2}),
    ("daal_chawal", "Daal Chawal", 350, "main", 15,
     ["daal chawal", "dal chawal", "دال چاول"], [],
     {"lentils": 0.15, "rice": 0.2, "cooking_oil": 0.03}),
    ("mutton_karahi_500g", "Mutton Karahi (Half)", 2200, "main", 35,
     ["mutton karahi half", "half mutton karahi", "مٹن کڑاہی ہاف", "آدھی مٹن کڑاہی"], ["milk"],
     {"mutton": 0.5, "yogurt": 0.1, "cooking_oil": 0.1}),
    ("mutton_karahi_1kg", "Mutton Karahi (Full)", 4200, "main", 40,
     ["mutton karahi full", "full mutton karahi", "kilo mutton karahi", "مٹن کڑاہی فل", "کلو مٹن کڑاہی"], ["milk"],
     {"mutton": 1.0, "yogurt": 0.2, "cooking_oil": 0.2}),
    ("mineral_water_500ml", "Mineral Water 500ml", 80, "drink", 1,
     ["mineral water", "water bottle", "pani ki bottle", "پانی کی بوتل"], [],
     {"water_bottles": 1}),
]


def expand_menu():
    today = datetime.now(ZoneInfo("Asia/Karachi")).date().isoformat()
    with SessionLocal() as db:
        # Never invent stock or overwrite an existing ingredient.
        for key, name, unit in [
            ("mutton", "Mutton", "kg"),
            ("water_bottles", "Mineral Water 500ml", "pcs"),
        ]:
            if db.get(IngredientModel, key) is None:
                db.add(IngredientModel(ingredient_id=key, name=name, unit=unit,
                                       stock=0, low_threshold=0))
        db.flush()

        added = 0
        for key, name, price, category, minutes, aliases, allergens, recipe in NEW_ITEMS:
            if db.get(MenuItemModel, key) is not None:
                continue
            ingredients = {i: db.get(IngredientModel, i) for i in recipe}
            missing = [i for i, row in ingredients.items() if row is None]
            if missing:
                raise ValueError(f"Seed existing ingredients first: {missing}")

            blocked = {}
            for i, row in ingredients.items():
                if row.expiry_date and row.expiry_date < today:
                    blocked[i] = "expired"
                elif row.stock < recipe[i]:
                    blocked[i] = "out_of_stock"

            db.add(MenuItemModel(
                id=key, name=name, price=price, category=category,
                available=not blocked, allergens=allergens, modifiers=[],
                type="item", aliases=aliases, tags=["halal"],
                prep_time_minutes=minutes, slots=[],
                recipe=[{"ingredient_id": i, "qty": q} for i, q in recipe.items()],
            ))
            db.flush()
            for i, q in recipe.items():
                db.add(RecipeModel(item_id=key, ingredient_id=i, qty=q))
            for i, reason in blocked.items():
                db.add(InventoryBlockModel(menu_item_id=key, ingredient_id=i,
                                           reason=reason))
            added += 1
        db.commit()
        print(f"Added {added} menu items. Total: {db.query(MenuItemModel).count()}")


if __name__ == "__main__":
    expand_menu()

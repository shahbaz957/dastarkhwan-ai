from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from app.db import SessionLocal
from app.models import IngredientModel, MenuItemModel
from app.ops.inventory import adjust_inventory, refresh_expiry_alerts


def restock_demo():
    today = datetime.now(ZoneInfo("Asia/Karachi")).date()

    # Simulated stock quantities and shelf lives
    stock_config = {
        "chicken": (50, 3),
        "beef": (30, 3),
        "yogurt": (20, 5),
        "mutton": (30, 3),
        "water_bottles": (100, 180),
    }

    with SessionLocal() as db:
        for ingredient_id, (target, days) in stock_config.items():
            ingredient = db.get(IngredientModel, ingredient_id)

            if ingredient is None:
                continue

            # Replace expired or nearly expired demo stock
            if (
                ingredient.expiry_date
                and ingredient.expiry_date
                <= (today + timedelta(days=1)).isoformat()
            ):
                if ingredient.stock > 0:
                    adjust_inventory(
                        ingredient,
                        action="wastage",
                        qty=ingredient.stock,
                        db=db,
                    )

                ingredient.expiry_date = (
                    today + timedelta(days=days)
                ).isoformat()

            # Replenish simulated inventory
            if ingredient.stock < target:
                if ingredient.stock == 0:
                    ingredient.expiry_date = (
                        today + timedelta(days=days)
                    ).isoformat()

                adjust_inventory(
                    ingredient,
                    action="in",
                    qty=target - ingredient.stock,
                    db=db,
                )

            print(
                f"{ingredient.name}: "
                f"{ingredient.stock} {ingredient.unit}"
            )

        db.flush()
        refresh_expiry_alerts(db)
        db.commit()

        items = db.query(MenuItemModel).all()

        print("\nMenu availability:")
        for item in items:
            status = "Available" if item.available else "Sold Out"
            print(f"{item.name}: {status}")

        print("\nDemo inventory updated successfully!")


if __name__ == "__main__":
    restock_demo()

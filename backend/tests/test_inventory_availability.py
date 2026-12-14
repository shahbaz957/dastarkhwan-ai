from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import Base
from app.models import IngredientModel, MenuItemModel, RecipeModel
from app.ops.inventory import adjust_inventory


def _db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_restock_preserves_manual_unavailable_state():
    db = _db()
    try:
        item = MenuItemModel(
            id="manual", name="Manual", price=100, category="test", available=False,
            prep_time_minutes=1, recipe=[{"ingredient_id": "flour", "qty": 1}, {"ingredient_id": "salt", "qty": 1}],
        )
        ingredient = IngredientModel(
            ingredient_id="flour", name="Flour", unit="kg", stock=0, low_threshold=0,
        )
        salt = IngredientModel(
            ingredient_id="salt", name="Salt", unit="kg", stock=0, low_threshold=0,
        )
        db.add_all([item, ingredient, salt])
        db.commit()

        adjust_inventory(ingredient, action="in", qty=1, db=db)

        assert item.available is False
    finally:
        db.close()


def test_restock_reopens_item_auto_blocked_for_inventory():
    db = _db()
    try:
        item = MenuItemModel(
            id="auto", name="Auto", price=100, category="test", available=True,
            prep_time_minutes=1, recipe=[{"ingredient_id": "flour", "qty": 1}],
        )
        ingredient = IngredientModel(
            ingredient_id="flour", name="Flour", unit="kg", stock=1, low_threshold=0,
        )
        db.add_all([item, ingredient])
        db.commit()

        adjust_inventory(ingredient, action="out", qty=1, db=db)
        assert item.available is False

        adjust_inventory(ingredient, action="in", qty=1, db=db)

        assert item.available is True
    finally:
        db.close()

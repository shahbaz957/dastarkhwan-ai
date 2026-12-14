from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401 — register every model with Base.
from app.db import Base
from app.models import IngredientModel, MenuItemModel, RecipeModel


@pytest.fixture
def db(monkeypatch):
    """Provide ordering tests an isolated in-memory database with predictable stock."""
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    monkeypatch.setattr("app.db.SessionLocal", session_factory)

    with session_factory() as session:
        session.add_all(
            [
                IngredientModel(
                    ingredient_id="test_chicken", name="Chicken", unit="kg",
                    stock=1000, low_threshold=0,
                ),
                IngredientModel(
                    ingredient_id="test_rice", name="Rice", unit="kg",
                    stock=1000, low_threshold=0,
                ),
                IngredientModel(
                    ingredient_id="test_yogurt", name="Yogurt", unit="kg",
                    stock=1000, low_threshold=0,
                ),
                IngredientModel(
                    ingredient_id="test_drink", name="Drink", unit="each",
                    stock=1000, low_threshold=0,
                ),
            ]
        )
        session.add_all(
            [
                MenuItemModel(
                    id="chicken_biryani", name="Chicken Biryani", price=450,
                    category="Biryani", available=True, allergens=[], modifiers=[],
                    type="item", aliases=["chicken biryani"], tags=[],
                    prep_time_minutes=25, recipe=[{"ingredient_id": "test_chicken", "qty": 1}, {"ingredient_id": "test_rice", "qty": 1}], slots=[],
                ),
                MenuItemModel(
                    id="beef_biryani", name="Beef Biryani", price=550,
                    category="Biryani", available=True, allergens=[], modifiers=[],
                    type="item", aliases=["beef biryani"], tags=[],
                    prep_time_minutes=25, recipe=[], slots=[],
                ),
                MenuItemModel(
                    id="chicken_karahi_full", name="Full Chicken Karahi", price=2800,
                    category="Karahi", available=True, allergens=[], modifiers=[],
                    type="item", aliases=["full chicken karahi"], tags=[],
                    prep_time_minutes=35, recipe=[], slots=[],
                ),
                MenuItemModel(
                    id="raita", name="Raita", price=100, category="Sides",
                    available=True, allergens=["dairy"], modifiers=[], type="item",
                    aliases=["raita"], tags=[], prep_time_minutes=5,
                    recipe=[{"ingredient_id": "test_yogurt", "qty": 1}], slots=[],
                ),
                MenuItemModel(
                    id="fresh_salad", name="Fresh Salad", price=120,
                    category="Sides", available=True, allergens=[], modifiers=[],
                    type="item", aliases=["salad"], tags=[], prep_time_minutes=5,
                    recipe=[], slots=[],
                ),
                MenuItemModel(
                    id="pepsi_345ml", name="Pepsi 345ml", price=100,
                    category="Drinks", available=True, allergens=[], modifiers=[],
                    type="item", aliases=["pepsi"], tags=[], prep_time_minutes=1,
                    recipe=[{"ingredient_id": "test_drink", "qty": 1}], slots=[],
                ),
                MenuItemModel(
                    id="deal_2", name="Deal 2", price=700, category="Deals",
                    available=True, allergens=[], modifiers=[], type="deal",
                    aliases=["deal 2"], tags=[], prep_time_minutes=30, recipe=[],
                    slots=[
                        {"slot_id": "main", "required": True, "choices": [{"item_id": "chicken_biryani"}, {"item_id": "beef_biryani"}]},
                        {"slot_id": "drink", "required": True, "choices": [{"item_id": "pepsi_345ml"}]},
                        {"slot_id": "side", "required": False, "choices": [{"item_id": "raita"}, {"item_id": "fresh_salad"}]},
                    ],
                ),
            ]
        )
        session.flush()
        session.add_all(
            [
                RecipeModel(item_id="chicken_biryani", ingredient_id="test_chicken", qty=1),
                RecipeModel(item_id="chicken_biryani", ingredient_id="test_rice", qty=1),
                RecipeModel(item_id="raita", ingredient_id="test_yogurt", qty=1),
                RecipeModel(item_id="pepsi_345ml", ingredient_id="test_drink", qty=1),
            ]
        )
        session.commit()

    try:
        with session_factory() as session:
            yield session
    finally:
        engine.dispose()

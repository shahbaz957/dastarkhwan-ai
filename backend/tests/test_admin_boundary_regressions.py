import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models import IngredientModel, MenuItemModel, PurchaseOrderModel, RecipeModel
from app.routers.inventory import patch_purchase_order
from app.tools.admin_tools import check_deal_stock_readiness, publish_deal
from app.routers.inventory import PurchaseOrderStatusPatch


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


def _dish(db):
    dish = MenuItemModel(id="dish", name="Dish", price=1000, category="main", available=True,
                         allergens=[], modifiers=[], type="item", aliases=[], tags=[], prep_time_minutes=10)
    ingredient = IngredientModel(ingredient_id="rice", name="Rice", unit="kg", stock=20, low_threshold=1)
    db.add_all([dish, ingredient])
    db.flush()
    db.add(RecipeModel(item_id="dish", ingredient_id="rice", qty=1))
    db.commit()


def test_publish_rejects_price_mismatch_with_authoritative_proposal(db):
    _dish(db)
    with pytest.raises(ValueError):
        publish_deal(db, deal_payload={"id": "cheap", "name": "Cheap", "item_ids": ["dish"],
                                       "normal_price": 1000, "deal_price": 1})


def test_readiness_blocks_missing_recipe_ingredient(db):
    _dish(db)
    db.delete(db.query(IngredientModel).filter_by(ingredient_id="rice").one())
    db.commit()
    result = check_deal_stock_readiness(db, ["dish"])
    assert result["ready"] is False
    assert any(blocker["type"] == "missing_ingredient" for blocker in result["blockers"])


def test_receipt_rejects_invalid_lines_and_repeat_receipt_is_idempotent(db):
    ingredient = IngredientModel(ingredient_id="rice", name="Rice", unit="kg", stock=2, low_threshold=1)
    po = PurchaseOrderModel(purchase_order_id="po1", status="approved", created_by="admin",
                            items=[{"ingredient_id": "rice", "qty": 3}], requires_admin_approval=True)
    db.add_all([ingredient, po])
    db.commit()
    patch_purchase_order("po1", PurchaseOrderStatusPatch(status="received"), db)
    assert db.query(IngredientModel).one().stock == 5
    with pytest.raises(HTTPException):
        patch_purchase_order("po1", PurchaseOrderStatusPatch(status="received"), db)
    assert db.query(IngredientModel).one().stock == 5


def test_receipt_rejects_unknown_or_nonpositive_line(db):
    po = PurchaseOrderModel(purchase_order_id="po2", status="approved", created_by="admin",
                            items=[{"ingredient_id": "missing", "qty": 0}], requires_admin_approval=True)
    db.add(po)
    db.commit()
    with pytest.raises(HTTPException):
        patch_purchase_order("po2", PurchaseOrderStatusPatch(status="received"), db)

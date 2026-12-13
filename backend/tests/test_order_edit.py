"""Order edit flow: one order id, cart update — no duplicate placement."""

from __future__ import annotations

import json

import pytest
from sqlalchemy.orm import Session

from app.agent.ordering_tools import OrderingContext, build_ordering_tools
from app.models import MenuItemModel, OrderModel
from app.services.confirm_order import EMPTY_CART, place_order_from_cart


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        if not session.query(MenuItemModel).filter(MenuItemModel.id == "chicken_biryani").first():
            pytest.skip("Menu not seeded")
        yield session
    finally:
        session.close()


from app.db import SessionLocal  # noqa: E402


def test_edit_order_updates_same_id_not_duplicate(db: Session):
    cart = {
        "items": [
            {
                "item_id": "chicken_biryani",
                "name": "Chicken Biryani",
                "qty": 1,
                "modifiers": {},
                "selections": {},
                "person_label": None,
                "unit_price": 450,
                "line_total": 450,
            }
        ],
        "subtotal": 450,
        "tax": 23,
        "total": 473,
    }
    placed = place_order_from_cart(db, cart=cart, channel="web")
    assert placed["ok"] is True
    first_id = placed["order_id"]
    count_before = db.query(OrderModel).count()

    ctx = OrderingContext(
        db=db,
        session_id="test_edit_sess",
        channel="web",
        state={"cart": dict(EMPTY_CART), "last_order_id": first_id, "order_id": first_id},
    )
    ctx.last_order_id = first_id
    tools = {t.name: t for t in build_ordering_tools(ctx)}

    loaded = json.loads(tools["begin_order_edit"].invoke({"order_id": first_id}))
    assert loaded["ok"] is True
    assert loaded["editing_order_id"] == first_id
    assert ctx.cart.get("items")

    added = json.loads(
        tools["add_item"].invoke({"item": "raita", "qty": 1})
    )
    assert added["ok"] is True

    updated = json.loads(tools["confirm_order"].invoke({"confirm": True}))
    assert updated["ok"] is True
    assert updated["order_id"] == first_id
    assert updated.get("updated") is True

    count_after = db.query(OrderModel).count()
    assert count_after == count_before

    order = db.query(OrderModel).filter(OrderModel.order_id == first_id).one()
    names = {line.name for line in order.items}
    assert "Raita" in names or "raita" in {n.lower() for n in names}
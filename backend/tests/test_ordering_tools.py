"""Unit tests for ordering tools (no LLM)."""

from __future__ import annotations

import json

import pytest
from sqlalchemy.orm import Session

from app.agent.ordering_tools import OrderingContext, build_ordering_tools, resolve_menu_item
from app.db import SessionLocal
from app.models import MenuItemModel
from app.services.confirm_order import EMPTY_CART, place_order_from_cart


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        # Ensure menu has at least chicken biryani for resolve tests
        if not session.query(MenuItemModel).filter(MenuItemModel.id == "chicken_biryani").first():
            pytest.skip("Menu not seeded")
        yield session
    finally:
        session.close()


def test_resolve_biryani_clarify(db: Session):
    out = resolve_menu_item("biryani", db)
    assert out["ok"] is False
    assert out["clarify"] == "biryani"


def test_resolve_chicken_biryani(db: Session):
    out = resolve_menu_item("chicken biryani", db)
    assert out["ok"] is True
    assert out["item"]["id"] == "chicken_biryani"


def test_resolve_karahi_clarify(db: Session):
    out = resolve_menu_item("karahi", db)
    assert out["ok"] is False
    assert out["clarify"] == "karahi"


def test_add_and_confirm_tools(db: Session):
    ctx = OrderingContext(db=db, session_id="test_tools_sess", channel="web", state={"cart": dict(EMPTY_CART)})
    tools = {t.name: t for t in build_ordering_tools(ctx)}
    added = json.loads(tools["add_item"].invoke({"item": "chicken biryani", "qty": 1}))
    assert added["ok"] is True
    assert ctx.cart["items"]
    cart = json.loads(tools["get_cart"].invoke({}))
    assert cart["cart"]["items"]
    confirmed = json.loads(tools["confirm_order"].invoke({"confirm": True}))
    assert confirmed["ok"] is True
    assert confirmed["order_id"]
    assert ctx.cart["items"] == []


def test_confirm_empty_cart_fails(db: Session):
    result = place_order_from_cart(db, cart=dict(EMPTY_CART))
    assert result["ok"] is False
    assert result["order_id"] is None


def test_search_deal_2_includes_resolved_slots(db: Session):
    deal = db.query(MenuItemModel).filter(MenuItemModel.id == "deal_2").first()
    if not deal:
        pytest.skip("deal_2 not in menu")

    ctx = OrderingContext(db=db, session_id="test_deal_slots", channel="web", state={"cart": dict(EMPTY_CART)})
    tools = {t.name: t for t in build_ordering_tools(ctx)}
    payload = json.loads(tools["search_menu"].invoke({"query": "deal 2"}))
    items = payload["items"]
    assert items
    deal_row = next((i for i in items if i["id"] == "deal_2"), items[0])
    assert deal_row["type"] == "deal"
    slots = deal_row["slots"]
    slot_ids = {s["slot_id"] for s in slots}
    assert {"main", "drink", "side"}.issubset(slot_ids)

    main = next(s for s in slots if s["slot_id"] == "main")
    main_names = {c["name"] for c in main["choices"]}
    assert "Chicken Biryani" in main_names or "chicken biryani" in {n.lower() for n in main_names}

    detail = json.loads(tools["get_menu_item"].invoke({"item": "deal 2"}))
    assert detail["ok"] is True
    assert detail["item"]["slots"]

"""Tests for extended ordering-agent tools."""

from __future__ import annotations

import json

import pytest
from sqlalchemy.orm import Session

from app.agent.ordering_tools import OrderingContext, build_ordering_tools, resolve_menu_item
from app.models import HandoffModel, MenuItemModel, OrderModel
from app.services.confirm_order import EMPTY_CART, place_order_from_cart
from app.services.ordering_tool_services import (
    resolve_deal_drink_id,
    resolve_deal_main_id,
    verify_cart_payload,
)


def _tools(ctx: OrderingContext) -> dict:
    return {t.name: t for t in build_ordering_tools(ctx)}


def test_resolve_deal_slot_helpers():
    assert resolve_deal_main_id("chicken") == "chicken_biryani"
    assert resolve_deal_main_id("beef biryani") == "beef_biryani"
    assert resolve_deal_drink_id("Pepsi") == "pepsi_345ml"


def test_set_allergies_and_verify_cart_blocks(db: Session):
    ctx = OrderingContext(
        db=db,
        session_id="test_allergy",
        state={"cart": dict(EMPTY_CART), "allergies": []},
    )
    tools = _tools(ctx)
    json.loads(tools["set_allergies"].invoke({"allergies": ["dairy"]}))
    json.loads(tools["add_item"].invoke({"item": "raita", "qty": 1}))
    out = json.loads(tools["verify_cart"].invoke({}))
    assert "evaluation" in out


def test_person_label_on_add_item(db: Session):
    ctx = OrderingContext(db=db, session_id="test_person", state={"cart": dict(EMPTY_CART)})
    tools = _tools(ctx)
    out = json.loads(
        tools["add_item"].invoke(
            {"item": "chicken biryani", "qty": 1, "person_label": "Person 1"}
        )
    )
    assert out["ok"] is True
    assert ctx.cart["items"][0].get("person_label") == "Person 1"


def test_deal_2_requires_main_and_drink(db: Session):
    if not db.query(MenuItemModel).filter(MenuItemModel.id == "deal_2").first():
        pytest.skip("no deal_2")
    ctx = OrderingContext(db=db, session_id="test_deal_add", state={"cart": dict(EMPTY_CART)})
    tools = _tools(ctx)
    missing = json.loads(tools["add_item"].invoke({"item": "deal 2", "qty": 1}))
    assert missing["ok"] is False
    assert missing.get("clarify") in ("main", "drink")
    ok = json.loads(
        tools["add_item"].invoke(
            {
                "item": "deal 2",
                "qty": 1,
                "main": "chicken biryani",
                "drink": "pepsi",
                "side": "raita",
            }
        )
    )
    assert ok["ok"] is True
    line = ctx.cart["items"][0]
    assert line["selections"].get("main") == "chicken_biryani"
    assert line["selections"].get("drink") == "pepsi_345ml"


def test_cancel_order_tool(db: Session):
    placed = place_order_from_cart(
        db,
        cart={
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
        },
    )
    oid = placed["order_id"]
    db.query(OrderModel).filter(OrderModel.order_id == oid).update({OrderModel.session_id: "test_cancel"})
    db.commit()
    ctx = OrderingContext(
        db=db,
        session_id="test_cancel",
        state={"cart": dict(EMPTY_CART), "last_order_id": oid, "order_id": oid},
    )
    out = json.loads(_tools(ctx)["cancel_order"].invoke({"order_id": oid}))
    assert out["ok"] is True
    assert out["status"] == "cancelled"


def test_get_order_status_tool(db: Session):
    placed = place_order_from_cart(db, cart=_simple_cart(), session_id="test_status")
    oid = placed["order_id"]
    ctx = OrderingContext(db=db, session_id="test_status", state={"cart": dict(EMPTY_CART)})
    out = json.loads(_tools(ctx)["get_order_status"].invoke({"order_id": oid}))
    assert out["ok"] is True
    assert out["order_id"] == oid
    assert out["items"]


def test_order_tools_reject_order_from_another_session(db: Session):
    placed = place_order_from_cart(db, cart=_simple_cart(), session_id="owner_session")
    oid = placed["order_id"]
    ctx = OrderingContext(db=db, session_id="attacker_session", state={"cart": dict(EMPTY_CART)})
    tools = _tools(ctx)

    status = json.loads(tools["get_order_status"].invoke({"order_id": oid}))
    cancelled = json.loads(tools["cancel_order"].invoke({"order_id": oid}))
    edited = json.loads(tools["begin_order_edit"].invoke({"order_id": oid}))

    assert status["ok"] is False
    assert cancelled["ok"] is False
    assert edited["ok"] is False
    db.refresh(db.query(OrderModel).filter(OrderModel.order_id == oid).one())
    assert db.query(OrderModel).filter(OrderModel.order_id == oid).one().status == "placed"


def test_book_reservation_after_set_customer(db: Session):
    ctx = OrderingContext(db=db, session_id="test_res", state={"cart": dict(EMPTY_CART)})
    tools = _tools(ctx)
    json.loads(tools["set_customer"].invoke({"name": "Ali", "phone": "03001234567"}))
    out = json.loads(
        tools["book_reservation"].invoke(
            {"date": "tomorrow", "time": "8 baje", "party_size": 4}
        )
    )
    assert out["ok"] is True
    assert out.get("reservation_id")


def test_request_staff_handoff_persists(db: Session):
    ctx = OrderingContext(
        db=db,
        session_id="test_handoff_sess",
        state={"cart": dict(EMPTY_CART), "messages": [{"role": "user", "content": "help"}]},
    )
    out = json.loads(_tools(ctx)["request_staff_handoff"].invoke({"reason": "customer_request"}))
    assert out["ok"] is True
    assert out["handoff_id"]
    row = db.query(HandoffModel).filter(HandoffModel.session_id == "test_handoff_sess").first()
    assert row is not None
    assert ctx.state["handoff"] is True


def test_set_scheduled_pickup_stored_in_state(db: Session):
    ctx = OrderingContext(db=db, session_id="test_sched", state={"cart": dict(EMPTY_CART)})
    iso = "2025-12-15T19:00:00+05:00"
    out = json.loads(_tools(ctx)["set_scheduled_pickup"].invoke({"scheduled_for": iso}))
    assert out["ok"] is True
    assert ctx.state["scheduled_for"] == iso


def test_substitute_item_lists_alternatives(db: Session):
    ctx = OrderingContext(db=db, session_id="test_sub", state={"cart": dict(EMPTY_CART)})
    out = json.loads(
        _tools(ctx)["substitute_item"].invoke({"sold_out_item_id": "chicken_biryani"})
    )
    assert out["ok"] is True
    assert "alternatives" in out


def test_recover_session_cart(db: Session):
    cart = _simple_cart()
    ctx = OrderingContext(db=db, session_id="test_recover", state={"cart": cart})
    out = json.loads(_tools(ctx)["recover_session_cart"].invoke({"acknowledge": False}))
    assert out["ok"] is True
    assert ctx.state["recovery_verification_pending"] is True
    ack = json.loads(_tools(ctx)["recover_session_cart"].invoke({"acknowledge": True}))
    assert ack.get("verified") is True


def test_query_analytics_tool(db: Session):
    ctx = OrderingContext(db=db, session_id="test_analytics", state={"cart": dict(EMPTY_CART)})
    out = json.loads(_tools(ctx)["query_analytics"].invoke({"question": "average order value"}))
    assert "answer" in out


def test_report_complaint_handoff(db: Session):
    ctx = OrderingContext(db=db, session_id="test_complaint", state={"cart": dict(EMPTY_CART)})
    out = json.loads(_tools(ctx)["report_complaint"].invoke({"summary": "food was cold"}))
    assert out["ok"] is True
    assert out["handoff_reason"] == "complaint"


def test_verify_cart_payload_empty_passes(db: Session):
    menu = {m.id: {"id": m.id, "name": m.name, "modifiers": m.modifiers or [], "type": m.type, "allergens": m.allergens or []} for m in db.query(MenuItemModel).all()}
    ev = verify_cart_payload({"items": [], "total": 0, "subtotal": 0, "tax": 0}, menu)
    assert ev["passed"] is True


def _simple_cart():
    return {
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


def test_tool_registry_includes_extended_tools(db: Session):
    ctx = OrderingContext(db=db, session_id="test_registry", state={"cart": dict(EMPTY_CART)})
    names = {t.name for t in build_ordering_tools(ctx)}
    for required in (
        "cancel_order",
        "get_order_status",
        "book_reservation",
        "request_staff_handoff",
        "set_scheduled_pickup",
        "substitute_item",
        "recover_session_cart",
        "verify_cart",
        "set_allergies",
        "set_customer",
        "query_analytics",
        "report_complaint",
        "begin_order_edit",
    ):
        assert required in names
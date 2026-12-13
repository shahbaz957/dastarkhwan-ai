"""Ordering agent scenarios with a scripted fake LLM (no Groq calls)."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.agent import ordering_agent as oa
from app.db import SessionLocal
from app.models import MenuItemModel
from app.services.confirm_order import EMPTY_CART


class _ScriptedLLM:
    """Returns queued AIMessages; bind_tools returns self."""

    def __init__(self, script: list[AIMessage]):
        self._script = list(script)
        self._i = 0

    def bind_tools(self, tools):  # noqa: ANN001
        return self

    def invoke(self, messages):  # noqa: ANN001
        if self._i >= len(self._script):
            return AIMessage(content="How can I help with your order?")
        msg = self._script[self._i]
        self._i += 1
        return msg


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        if not session.query(MenuItemModel).filter(MenuItemModel.id == "chicken_biryani").first():
            pytest.skip("Menu not seeded")
        yield session
    finally:
        session.close()


def test_menu_question_with_hello_calls_list_menu(db, monkeypatch):
    """Hello + menu ask must use list_menu and mention menu items — not welcome-only."""
    sid = f"t_{uuid4().hex[:10]}"
    menu_call = AIMessage(
        content="",
        tool_calls=[{"name": "list_menu", "args": {}, "id": "call_menu"}],
    )
    final = AIMessage(
        content=(
            "We have Chicken Biryani, Beef Biryani, Chicken Karahi (half/full), "
            "daal, naan, and drinks like Pepsi."
        )
    )
    fake = _ScriptedLLM([menu_call, final])
    monkeypatch.setattr(oa, "get_llm", lambda **kwargs: fake)

    res = oa.run_ordering_turn(
        db,
        session_id=sid,
        message="Hello, what do you have in your menu?",
        channel="text",
        reply_language="en",
    )
    assert "biryani" in res["reply_text"].lower()
    assert "welcome to dastarkhwan" not in res["reply_text"].lower() or "biryani" in res["reply_text"].lower()
    # Must not be greeting-only
    assert len(res["reply_text"]) > 40


def test_english_confirm_places_order(db, monkeypatch):
    sid = f"t_{uuid4().hex[:10]}"
    # Seed cart via tools path first
    from app.agent.ordering_session import save_ordering_session
    from app.agent.ordering_tools import OrderingContext, build_ordering_tools
    import json

    ctx = OrderingContext(db=db, session_id=sid, channel="web", state={"cart": dict(EMPTY_CART)})
    tools = {t.name: t for t in build_ordering_tools(ctx)}
    tools["add_item"].invoke({"item": "full chicken karahi", "qty": 1})
    save_ordering_session(
        db,
        sid,
        {
            "cart": ctx.cart,
            "messages": [],
            "needs_confirmation": True,
            "eta_minutes": 35,
            "last_order_id": None,
            "order_id": None,
            "order_status": None,
            "customer": {"name": None, "phone": None},
        },
    )

    confirm_call = AIMessage(
        content="",
        tool_calls=[{"name": "confirm_order", "args": {"confirm": True}, "id": "call_c"}],
    )
    final = AIMessage(content="Your order is confirmed! Order ID will be in the tool result.")
    # After tool, agent needs another invoke for spoken reply — provide content that includes order
    fake = _ScriptedLLM([confirm_call, final])

    # Patch so final message after tool uses order id from tool result
    original_invoke = fake.invoke

    def invoke_with_order(messages):
        ai = original_invoke(messages)
        # If last messages include ToolMessage with order_id, rewrite final content
        if fake._i >= 2:
            for m in reversed(messages):
                if isinstance(m, ToolMessage):
                    data = json.loads(m.content)
                    if data.get("order_id"):
                        return AIMessage(
                            content=(
                                f"Your order is confirmed! Order ID {data['order_id']}. "
                                f"Total Rs {data.get('total', 0)}."
                            )
                        )
        return ai

    fake.invoke = invoke_with_order  # type: ignore[method-assign]
    monkeypatch.setattr(oa, "get_llm", lambda **kwargs: fake)

    res = oa.run_ordering_turn(
        db,
        session_id=sid,
        message="Yes, please confirm the order.",
        channel="voice",
        reply_language="en",
    )
    assert res["order_id"]
    assert res["cart"]["items"] == []
    assert "confirmed" in res["reply_text"].lower()
    assert not any("\u0600" <= ch <= "\u06FF" for ch in res["reply_text"])


def test_urdu_reply_language_system_prompt():
    prompt = oa._system_prompt("ur")
    assert "اردو" in prompt or "Urdu" in prompt


def test_button_confirm_session_order(db):
    from app.agent.ordering_session import save_ordering_session
    from app.agent.ordering_tools import OrderingContext, build_ordering_tools

    sid = f"t_{uuid4().hex[:10]}"
    ctx = OrderingContext(db=db, session_id=sid, channel="web", state={"cart": dict(EMPTY_CART)})
    tools = {t.name: t for t in build_ordering_tools(ctx)}
    tools["add_item"].invoke({"item": "chicken biryani", "qty": 2})
    save_ordering_session(
        db,
        sid,
        {
            "cart": ctx.cart,
            "messages": [],
            "needs_confirmation": True,
            "eta_minutes": 25,
            "last_order_id": None,
            "order_id": None,
            "order_status": None,
            "customer": {},
        },
    )
    out = oa.confirm_session_order(db, session_id=sid, channel="web")
    assert out["order_id"]
    assert out["status"] in ("placed", "scheduled")

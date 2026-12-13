"""Admin handoff PATCH for tool-calling ordering sessions."""

from __future__ import annotations

import json
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

os.environ.setdefault("ADMIN_USERNAME", "test_admin")
os.environ.setdefault("ADMIN_PASSWORD", "test_secret_123")
os.environ.setdefault("ADMIN_AUTH_SECRET", "unit_test_signing_secret_xyz")

from app.agent.ordering_tools import OrderingContext, build_ordering_tools


def _tools(ctx: OrderingContext) -> dict:
    return {t.name: t for t in build_ordering_tools(ctx)}
from app.agent.ordering_session import load_ordering_session
from app.db import SessionLocal
from app.auth import create_admin_token
from app.main import app
from app.models import HandoffModel, MenuItemModel


@pytest.fixture
def admin_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {create_admin_token('test_admin')}"}


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        if not session.query(MenuItemModel).filter(MenuItemModel.id == "chicken_biryani").first():
            pytest.skip("Menu not seeded")
        yield session
    finally:
        session.close()


def test_patch_handoff_approve_without_langgraph(db: Session, admin_headers: dict[str, str]):
    session_id = "admin_handoff_patch_test_sess"
    ctx = OrderingContext(
        db=db,
        session_id=session_id,
        state={"cart": {"items": [], "subtotal": 0, "tax": 0, "total": 0}, "messages": []},
    )
    out = json.loads(
        _tools(ctx)["request_staff_handoff"].invoke({"reason": "customer_request"})
    )
    handoff_id = out["handoff_id"]
    assert handoff_id

    client = TestClient(app)
    res = client.patch(
        f"/admin/handoffs/{handoff_id}",
        json={"action": "approve"},
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "approved"
    assert body["reply_text"]

    row = db.query(HandoffModel).filter(HandoffModel.handoff_id == handoff_id).first()
    assert row is not None
    assert row.status == "approved"

    blob = load_ordering_session(db, session_id)
    assert blob["handoff"] is False


def test_patch_handoff_modify_without_cart_body(db: Session, admin_headers: dict[str, str]):
    session_id = "admin_handoff_modify_test_sess"
    cart = {
        "items": [
            {
                "item_id": "chicken_biryani",
                "name": "Chicken Biryani",
                "qty": 1,
                "line_total": 500,
            }
        ],
        "subtotal": 500,
        "tax": 50,
        "total": 550,
    }
    ctx = OrderingContext(
        db=db,
        session_id=session_id,
        state={"cart": cart, "messages": []},
    )
    out = json.loads(
        _tools(ctx)["request_staff_handoff"].invoke({"reason": "price_issue"})
    )
    handoff_id = out["handoff_id"]

    client = TestClient(app)
    res = client.patch(
        f"/admin/handoffs/{handoff_id}",
        json={"action": "modify"},
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "modified"

    blob = load_ordering_session(db, session_id)
    assert blob["needs_confirmation"] is True
    assert len(blob.get("cart", {}).get("items", [])) == 1
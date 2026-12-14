"""Comprehensive automated tests for Admin Auth, CRUD, Multi-Agent Copilot,
Audit Log + Undo, and the Revenue Booster Low-Stock Combo Deal scenario.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend package is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Configure isolated admin auth env vars for tests
os.environ["ADMIN_USERNAME"] = "test_admin"
os.environ["ADMIN_PASSWORD"] = "test_secret_123"
os.environ["ADMIN_AUTH_SECRET"] = "unit_test_signing_secret_xyz"

from app.db import Base, get_db  # noqa: E402
from app.models import (  # noqa: E402
    AgentTraceModel,
    HandoffModel,
    IngredientModel,
    MenuItemModel,
    OrderItemModel,
    OrderModel,
    RecipeModel,
    ReservationModel,
)
from app.routers.admin import router as admin_router  # noqa: E402
from app.routers.admin_agent import router as admin_agent_router  # noqa: E402
from app.routers.analytics import router as analytics_router  # noqa: E402
from app.routers.auth import router as auth_router  # noqa: E402
from app.routers.feedback import router as feedback_router  # noqa: E402
from app.routers.handoffs import router as handoffs_router  # noqa: E402
from app.routers.inventory import router as inventory_router  # noqa: E402
from app.routers.reservations import router as reservations_router  # noqa: E402


def _build_test_app():
    os.environ["ADMIN_USERNAME"] = "test_admin"
    os.environ["ADMIN_PASSWORD"] = "test_secret_123"
    os.environ["ADMIN_AUTH_SECRET"] = "unit_test_signing_secret_xyz"
    tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_db.close()
    engine = create_engine(
        f"sqlite:///{tmp_db.name}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    app = FastAPI()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    # Register routers + public /menu
    app.include_router(auth_router)
    app.include_router(admin_router)
    app.include_router(admin_agent_router)
    app.include_router(analytics_router)
    app.include_router(feedback_router)
    app.include_router(handoffs_router)
    app.include_router(inventory_router)
    app.include_router(reservations_router)

    @app.get("/menu")
    def public_menu():
        db = TestingSession()
        try:
            items = db.query(MenuItemModel).all()
            return {
                "items": [
                    {
                        "id": i.id,
                        "name": i.name,
                        "price": i.price,
                        "type": i.type,
                        "available": i.available,
                        "slots": i.slots or [],
                    }
                    for i in items
                ]
            }
        finally:
            db.close()

    # Seed realistic data
    db = TestingSession()
    try:
        db.add_all(
            [
                MenuItemModel(
                    id="chicken_biryani",
                    name="Chicken Biryani",
                    price=550,
                    category="mains",
                    available=True,
                    allergens=[],
                    modifiers=[],
                    type="item",
                    aliases=["biryani"],
                    tags=["popular"],
                    prep_time_minutes=20,
                ),
                MenuItemModel(
                    id="cold_drink",
                    name="Cold Drink",
                    price=120,
                    category="drinks",
                    available=True,
                    allergens=[],
                    modifiers=[],
                    type="item",
                    aliases=["pepsi", "drink"],
                    tags=["drink"],
                    prep_time_minutes=2,
                ),
                MenuItemModel(
                    id="raita",
                    name="Mint Raita",
                    price=100,
                    category="sides",
                    available=True,
                    allergens=[],
                    modifiers=[],
                    type="item",
                    aliases=["mint raita"],
                    tags=["side"],
                    prep_time_minutes=3,
                ),
            ]
        )
        db.add_all(
            [
                IngredientModel(
                    ingredient_id="chicken",
                    name="Chicken",
                    unit="kg",
                    stock=25.0,
                    low_threshold=5.0,
                    expiry_date="2027-01-15",
                    supplier="Fresh Poultry",
                ),
                IngredientModel(
                    ingredient_id="cold_drink_can",
                    name="Cold Drink Can",
                    unit="pcs",
                    stock=3.0,  # Intentionally LOW STOCK to test deal blocker!
                    low_threshold=15.0,
                    expiry_date="2027-06-01",
                    supplier="Beverage Co",
                ),
                IngredientModel(
                    ingredient_id="yogurt",
                    name="Yogurt",
                    unit="kg",
                    stock=20.0,
                    low_threshold=4.0,
                    expiry_date="2027-01-10",
                    supplier="Dairy Best",
                ),
            ]
        )
        db.add_all(
            [
                RecipeModel(item_id="chicken_biryani", ingredient_id="chicken", qty=0.3),
                RecipeModel(item_id="cold_drink", ingredient_id="cold_drink_can", qty=1.0),
                RecipeModel(item_id="raita", ingredient_id="yogurt", qty=0.2),
            ]
        )
        order = OrderModel(
            order_id="ord_test_1",
            status="placed",
            subtotal=550,
            tax=0,
            total=550,
            created_at="2026-12-13T18:00:00+00:00",
            channel="web",
            eta_minutes=25,
            customer_name="Ali",
            phone_masked="0300-***1234",
            order_type="takeaway",
            pickup_code="PK-101",
        )
        order.items.append(
            OrderItemModel(
                item_id="chicken_biryani",
                name="Chicken Biryani",
                qty=1,
                unit_price=550,
                line_total=550,
            )
        )
        db.add(order)
        db.add(
            ReservationModel(
                reservation_id="res_test_1",
                name="Sara",
                phone_masked="0321-***5678",
                date="2026-12-20",
                time="20:00",
                starts_at="2026-12-20T20:00:00",
                party_size=4,
                status="confirmed",
            )
        )
        db.add(
            HandoffModel(
                handoff_id="ho_test_1",
                session_id="sess_1",
                reason="repeated_clarification",
                transcript=["User: biryani special chahiye"],
                cart={"items": [], "total": 550},
                status="pending",
            )
        )
        db.add(
            AgentTraceModel(
                session_id="sess_1",
                timestamp="2026-12-13T18:05:00+00:00",
                user_message="please give me murgh biryani plate",
                agent_reply="Sorry, I didn't catch that item.",
                evaluation={"failure_category": "wrong_item"},
                passed=False,
            )
        )
        db.commit()
    finally:
        db.close()

    return app, engine, tmp_db.name


def _login(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/admin/auth/login",
        json={"username": "test_admin", "password": "test_secret_123"},
    )
    assert res.status_code == 200, res.text
    token = res.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_admin_auth_blocks_unauthenticated_and_allows_login():
    app, engine, db_path = _build_test_app()
    try:
        client = TestClient(app)
        assert client.get("/admin/queue").status_code == 401
        assert client.get("/admin/inventory").status_code == 401
        assert client.get("/admin/handoffs").status_code == 401
        assert client.get("/admin/purchase-orders").status_code == 401
        assert client.get("/admin/feedback").status_code == 401
        assert client.get("/admin/traces").status_code == 401
        assert client.post("/admin/agent/chat", json={"message": "hi"}).status_code == 401

        bad = client.post(
            "/admin/auth/login",
            json={"username": "test_admin", "password": "wrong"},
        )
        assert bad.status_code == 401

        headers = _login(client)
        me = client.get("/admin/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["username"] == "test_admin"
    finally:
        engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)


def test_all_new_crud_operations():
    app, engine, db_path = _build_test_app()
    try:
        client = TestClient(app)
        headers = _login(client)

        # Menu Create / Patch / Delete
        cm = client.post(
            "/admin/menu",
            headers=headers,
            json={"name": "Seekh Kabab", "price": 450, "category": "bbq", "prep_time_minutes": 15},
        )
        assert cm.status_code == 200, cm.text
        item_id = cm.json()["id"]
        assert client.patch(f"/admin/menu/{item_id}", headers=headers, json={"price": 480}).json()["price"] == 480
        assert client.delete(f"/admin/menu/{item_id}", headers=headers).status_code == 200

        # Ingredient Create / Patch / Delete
        ci = client.post(
            "/admin/inventory",
            headers=headers,
            json={"ingredient_id": "garlic", "name": "Garlic", "unit": "kg", "stock": 5, "low_threshold": 2},
        )
        assert ci.status_code == 200, ci.text
        assert client.patch("/admin/inventory/garlic", headers=headers, json={"supplier": "Local Farm"}).json()["supplier"] == "Local Farm"
        assert client.delete("/admin/inventory/garlic", headers=headers).status_code == 200

        # Recipes PUT / GET / DELETE
        rp = client.put(
            "/admin/recipes/raita",
            headers=headers,
            json={"lines": [{"ingredient_id": "yogurt", "qty": 0.25}]},
        )
        assert rp.status_code == 200
        assert rp.json()["lines"][0]["qty"] == 0.25
        assert client.get("/admin/recipes/raita", headers=headers).status_code == 200
        assert client.delete("/admin/recipes/raita", headers=headers).status_code == 200

        # Purchase Orders GET / POST / PATCH (approve -> received updates stock!) / DELETE
        po_res = client.post(
            "/admin/purchase-orders",
            headers=headers,
            json={
                "items": [
                    {
                        "ingredient_id": "chicken",
                        "name": "Chicken",
                        "qty": 10,
                        "unit": "kg",
                        "supplier": "Fresh Poultry",
                    }
                ]
            },
        )
        assert po_res.status_code == 200
        po_id = po_res.json()["purchase_order_id"]
        assert len(client.get("/admin/purchase-orders", headers=headers).json()["purchase_orders"]) == 1
        assert client.patch(f"/admin/purchase-orders/{po_id}", headers=headers, json={"status": "approved"}).status_code == 200
        assert client.patch(f"/admin/purchase-orders/{po_id}", headers=headers, json={"status": "received"}).json()["status"] == "received"
        inv = {i["ingredient_id"]: i["stock"] for i in client.get("/admin/inventory", headers=headers).json()["ingredients"]}
        assert inv["chicken"] == 35.0  # 25 + 10

        # Handoffs GET + PATCH with custom reply
        ho_list = client.get("/admin/handoffs", headers=headers)
        assert ho_list.status_code == 200
        assert len(ho_list.json()) == 1
        ho_patch = client.patch(
            "/admin/handoffs/ho_test_1",
            headers=headers,
            json={"action": "modify", "reply_text": "We have added your special request."},
        )
        assert ho_patch.status_code == 200
        assert ho_patch.json()["status"] == "modified"

        # Reservations PATCH + DELETE
        res_patch = client.patch(
            "/admin/reservations/res_test_1",
            headers=headers,
            json={"status": "seated", "party_size": 5},
        )
        assert res_patch.status_code == 200
        assert res_patch.json()["status"] == "seated"
        assert res_patch.json()["party_size"] == 5
        assert client.delete("/admin/reservations/res_test_1", headers=headers).status_code == 200

        # Feedback public POST + admin GET + PATCH
        fb_post = client.post("/feedback", json={"order_id": "ord_test_1", "rating": 5, "tags": ["fast"]})
        assert fb_post.status_code == 200
        fb_id = fb_post.json()["id"]
        assert len(client.get("/admin/feedback", headers=headers).json()["feedback"]) == 1
        assert client.patch(f"/admin/feedback/{fb_id}", headers=headers, json={"status": "resolved"}).json()["status"] == "resolved"

        # Order History & Traces
        assert len(client.get("/admin/orders?q=Ali", headers=headers).json()["orders"]) == 1
        assert len(client.get("/admin/traces?passed=false", headers=headers).json()["traces"]) == 1
    finally:
        engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)


def test_revenue_booster_low_stock_block_restock_and_publish():
    app, engine, db_path = _build_test_app()
    try:
        client = TestClient(app)
        headers = _login(client)

        # 1. Ask Revenue Booster to create a combo with chicken_biryani + cold_drink (cold_drink_can is LOW STOCK!)
        chat_res = client.post(
            "/admin/agent/chat",
            headers=headers,
            json={
                "message": "Revenue is not good today, make combo deals to boost sales",
                "item_ids": ["chicken_biryani", "cold_drink"],
            },
        )
        assert chat_res.status_code == 200, chat_res.text
        data = chat_res.json()
        assert data["agent_name"] == "Revenue Booster"
        assert data["deal_proposal"]["ready_to_publish"] is False
        assert data["pending_action"]["blocked"] is True
        assert any(
            b.get("ingredient_id") == "cold_drink_can"
            for b in data["deal_proposal"]["stock_readiness"]["blockers"]
        )

        # 2. Attempting to publish while stock is low MUST fail with 409
        blocked_exec = client.post(
            "/admin/agent/execute",
            headers=headers,
            json={"action_type": "publish_deal", "payload": data["deal_proposal"]},
        )
        assert blocked_exec.status_code == 409

        # 3. Admin adds stock for cold_drink_can
        restock = client.post(
            "/admin/inventory/cold_drink_can/adjust",
            headers=headers,
            json={"type": "in", "qty": 30},
        )
        assert restock.status_code == 200
        assert restock.json()["stock"] == 33.0

        # 4. Agent re-checks stock readiness -> NOW READY!
        recheck = client.post(
            "/admin/agent/deals/check-stock",
            headers=headers,
            json={"item_ids": ["chicken_biryani", "cold_drink"], "name": "Biryani Feast Combo"},
        )
        assert recheck.status_code == 200
        deal = recheck.json()
        assert deal["ready_to_publish"] is True

        # 5. Reject tampered price and slot payloads before publishing.
        bad_price = {**deal, "deal_price": 1}
        rejected_price = client.post(
            "/admin/agent/execute", headers=headers,
            json={"action_type": "publish_deal", "payload": bad_price},
        )
        assert rejected_price.status_code == 409
        bad_slots = {**deal, "slots": [{"name": "items", "options": ["raita"]}]}
        rejected_slots = client.post(
            "/admin/agent/execute", headers=headers,
            json={"action_type": "publish_deal", "payload": bad_slots},
        )
        assert rejected_slots.status_code == 409

        # 6. Admin approves & publishes deal -> appears in public /menu!
        pub = client.post(
            "/admin/agent/execute",
            headers=headers,
            json={"action_type": "publish_deal", "payload": deal},
        )
        assert pub.status_code == 200, pub.text
        deal_id = pub.json()["result"]["id"]

        menu_ids = {i["id"] for i in client.get("/menu").json()["items"]}
        assert deal_id in menu_ids

        # 6. Track deal performance & verify audit log recorded it
        perf = client.get(f"/admin/agent/deals/{deal_id}/performance", headers=headers)
        assert perf.status_code == 200
        assert perf.json()["deal_id"] == deal_id

        logs = client.get("/admin/audit-logs", headers=headers).json()["logs"]
        assert any(log["tool_name"] == "publish_deal" and log["entity_id"] == deal_id for log in logs)
    finally:
        engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)


def test_copilot_specialists_audit_undo_and_self_healing_aliases():
    app, engine, db_path = _build_test_app()
    try:
        client = TestClient(app)
        headers = _login(client)

        # Kitchen Ops
        k = client.post("/admin/agent/chat", headers=headers, json={"message": "How is the kitchen queue?"})
        assert k.status_code == 200
        assert k.json()["agent_name"] == "Kitchen Ops"

        # Daily Briefing
        b = client.get("/admin/agent/briefing", headers=headers)
        assert b.status_code == 200
        assert b.json()["revenue"] == 550

        # Toggle availability via agent + Undo!
        toggle = client.post(
            "/admin/agent/execute",
            headers=headers,
            json={"action_type": "toggle_availability", "payload": {"item_id": "raita", "available": False}},
        )
        assert toggle.status_code == 200
        assert toggle.json()["result"]["available"] is False

        logs = client.get("/admin/audit-logs", headers=headers).json()["logs"]
        toggle_log = next(l for l in logs if l["tool_name"] == "toggle_item_availability")
        undo = client.post(f"/admin/audit-logs/{toggle_log['id']}/undo", headers=headers)
        assert undo.status_code == 200

        items = {i["id"]: i["available"] for i in client.get("/menu").json()["items"]}
        assert items["raita"] is True

        # Self-healing alias suggestions
        sugg = client.get("/admin/agent/alias-suggestions", headers=headers).json()["suggestions"]
        assert len(sugg) >= 1
        qa = client.post("/admin/agent/chat", headers=headers, json={"message": "Show failed AI chats"})
        assert qa.status_code == 200
        assert qa.json()["agent_name"] == "Analytics & QA"

        # Multi-agent architecture & tool docstrings
        arch = client.get("/admin/agent/architecture", headers=headers)
        assert arch.status_code == 200
        specialists = arch.json()["specialists"]
        assert len(specialists) == 5
        callable_tools = {tool["name"] for specialist in specialists for tool in specialist["tools"]}
        assert not callable_tools.intersection({
            "tool_bulk_update_orders", "tool_log_stock_adjustment",
            "tool_toggle_item_availability", "tool_update_menu_item", "tool_publish_deal",
        })
        for sp in specialists:
            assert len(sp["tools"]) >= 2
            for t in sp["tools"]:
                assert t["description"], f"Missing docstring on tool {t['name']}"
    finally:
        engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)


def test_kitchen_queue_advance_pickups_and_customer_flows():
    app, engine, db_path = _build_test_app()
    try:
        client = TestClient(app)
        headers = _login(client)

        # 1. Kitchen Queue lifecycle: placed -> accepted -> preparing -> ready -> completed
        for next_status in ("accepted", "preparing", "ready", "completed"):
            res = client.patch(
                "/admin/orders/ord_test_1",
                headers=headers,
                json={"status": next_status},
            )
            assert res.status_code == 200, f"Failed transition to {next_status}: {res.text}"
            assert res.json()["status"] == next_status

        # 2. Advance Pickups lifecycle: scheduled -> due_soon -> preparing -> ready_for_pickup -> picked_up
        # The API responds with client-facing aliases for these persisted statuses.
        db_gen = next(iter(app.dependency_overrides.values()))()
        db_session = next(db_gen)
        pickup_order = OrderModel(
            order_id="ord_pickup_1",
            status="scheduled",
            subtotal=550,
            tax=0,
            total=550,
            created_at="2026-12-13T18:00:00+00:00",
            scheduled_for="2026-12-13T20:00:00+00:00",
            start_preparing_at="2026-12-13T19:30:00+00:00",
            channel="web",
            eta_minutes=20,
            customer_name="Pickup Guest",
            phone_masked="0300-***9999",
            order_type="pickup",
            pickup_code="PK-999",
        )
        db_session.add(pickup_order)
        db_session.commit()
        db_session.close()

        assert len(client.get("/admin/advance-pickups", headers=headers).json()["advance_pickups"]) == 1
        expected_client_status = {
            "due_soon": "due_soon",
            "preparing": "preparing",
            "ready_for_pickup": "ready",
            "picked_up": "completed",
        }
        for next_status, client_status in expected_client_status.items():
            res = client.patch(
                "/admin/orders/ord_pickup_1",
                headers=headers,
                json={"status": next_status},
            )
            assert res.status_code == 200, f"Pickup transition to {next_status} failed: {res.text}"
            assert res.json()["status"] == client_status

        # 3. Customer public endpoints stay open without admin auth:
        # GET /menu, POST /reservations, POST /feedback
        assert client.get("/menu").status_code == 200
        cust_res = client.post(
            "/reservations",
            json={
                "name": "Customer Guest",
                "phone": "03001234567",
                "date": "2026-12-25",
                "time": "20:00",
                "party_size": 4,
            },
        )
        assert cust_res.status_code == 200, cust_res.text
        assert cust_res.json()["status"] == "confirmed"

        # 4. All 3 Handoff buttons (approve, modify, reject) keep proper staff reply
        db_gen2 = next(iter(app.dependency_overrides.values()))()
        db2 = next(db_gen2)
        db2.add_all(
            [
                HandoffModel(
                    handoff_id="ho_approve_1",
                    session_id="s_a",
                    reason="test",
                    transcript=[],
                    cart={"items": [], "total": 0},
                    status="pending",
                ),
                HandoffModel(
                    handoff_id="ho_modify_1",
                    session_id="s_m",
                    reason="test",
                    transcript=[],
                    cart={"items": [], "total": 0},
                    status="pending",
                ),
                HandoffModel(
                    handoff_id="ho_reject_1",
                    session_id="s_r",
                    reason="test",
                    transcript=[],
                    cart={"items": [], "total": 0},
                    status="pending",
                ),
            ]
        )
        db2.commit()
        db2.close()

        r_app = client.patch("/admin/handoffs/ho_approve_1", headers=headers, json={"action": "approve"})
        assert r_app.status_code == 200
        assert r_app.json()["status"] == "approved"
        assert "approve" in r_app.json()["reply_text"].lower()

        r_mod = client.patch("/admin/handoffs/ho_modify_1", headers=headers, json={"action": "modify"})
        assert r_mod.status_code == 200
        assert r_mod.json()["status"] == "modified"
        assert r_mod.json()["reply_text"]

        r_rej = client.patch("/admin/handoffs/ho_reject_1", headers=headers, json={"action": "reject"})
        assert r_rej.status_code == 200
        assert r_rej.json()["status"] == "rejected"
        assert "reject" in r_rej.json()["reply_text"].lower()
    finally:
        engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)

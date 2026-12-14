import os

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_order_ownership.sqlite")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import get_db
from sqlalchemy.pool import StaticPool
from fastapi import FastAPI
from app.routers.orders import router as orders_router
from app.models import Base, OrderModel, SessionModel


def test_customer_order_mutations_require_matching_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine)
    Base.metadata.create_all(engine)
    db = TestingSession()
    app = FastAPI()
    app.include_router(orders_router)
    db.add_all([
        OrderModel(order_id="owned", status="placed", created_at="now", channel="web", session_id="owner"),
        OrderModel(order_id="legacy", status="placed", created_at="now", channel="web"),
        SessionModel(session_id="owner"),
    ])
    db.commit()
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)
    try:
        assert client.get("/orders/owned", params={"session_id": "other"}).status_code == 404
        assert client.get("/orders/owned", params={"session_id": "owner"}).status_code == 200
        assert client.post("/orders/owned/cancel", params={"session_id": "other"}).status_code == 404
        assert client.post("/orders/owned/begin-edit", json={"session_id": "other"}).status_code == 404
        assert client.get("/orders/legacy", params={"session_id": "owner"}).status_code == 404
    finally:
        app.dependency_overrides.clear()
        db.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_admin_status_alias_accepts_ready_for_pickup():
    from app.routers.admin import _normalize_status

    assert _normalize_status("ready_for_pickup") == "ready_for_pickup"

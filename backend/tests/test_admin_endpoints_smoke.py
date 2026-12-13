"""Smoke-test admin GET routes return 200."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

os.environ.setdefault("ADMIN_USERNAME", "test_admin")
os.environ.setdefault("ADMIN_PASSWORD", "test_secret_123")
os.environ.setdefault("ADMIN_AUTH_SECRET", "unit_test_signing_secret_xyz")

from app.auth import create_admin_token
from app.db import SessionLocal
from app.main import app
from app.models import MenuItemModel

ADMIN_GETS = [
    "/admin/queue",
    "/admin/advance-pickups",
    "/admin/reservations",
    "/admin/inventory",
    "/admin/inventory/alerts",
    "/admin/analytics",
    "/admin/daily-summary",
    "/admin/failures",
    "/admin/handoffs",
    "/menu",
    "/health",
]


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def admin_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {create_admin_token('test_admin')}"}


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        if not session.query(MenuItemModel).first():
            pytest.skip("Database not seeded")
        yield session
    finally:
        session.close()


@pytest.mark.parametrize("path", ADMIN_GETS)
def test_admin_get_smoke(
    client: TestClient, db: Session, path: str, admin_headers: dict[str, str]
):
    del db
    headers = admin_headers if path.startswith("/admin/") else {}
    res = client.get(path, headers=headers)
    assert res.status_code == 200, f"{path}: {res.text[:200]}"
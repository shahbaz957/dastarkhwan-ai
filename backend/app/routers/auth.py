from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from app.auth import (
    DEFAULT_TTL_SECONDS,
    TOKEN_COOKIE_NAME,
    create_admin_token,
    require_admin,
    verify_admin_credentials,
)

router = APIRouter()


class AdminLoginRequest(BaseModel):
    username: str
    password: str


@router.post("/admin/auth/login")
def admin_login(payload: AdminLoginRequest, response: Response) -> dict[str, Any]:
    if not verify_admin_credentials(payload.username, payload.password):
        raise HTTPException(status_code=401, detail="Invalid admin username or password")

    username = payload.username.strip()
    token = create_admin_token(username, ttl_seconds=DEFAULT_TTL_SECONDS)
    response.set_cookie(
        key=TOKEN_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=DEFAULT_TTL_SECONDS,
        path="/",
    )
    return {
        "ok": True,
        "username": username,
        "token": token,
        "expires_in": DEFAULT_TTL_SECONDS,
    }


@router.get("/admin/auth/me")
def admin_me(username: str = Depends(require_admin)) -> dict[str, Any]:
    return {"ok": True, "username": username}


@router.post("/admin/auth/logout")
def admin_logout(response: Response) -> dict[str, Any]:
    response.delete_cookie(key=TOKEN_COOKIE_NAME, path="/")
    return {"ok": True}

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from fastapi import Cookie, Header, HTTPException

TOKEN_COOKIE_NAME = "admin_token"
DEFAULT_TTL_SECONDS = 60 * 60 * 24  # 24 hours
_FALLBACK_SECRET = secrets.token_hex(32)


def get_admin_credentials() -> tuple[str, str]:
    username = (os.getenv("ADMIN_USERNAME") or "").strip()
    password = os.getenv("ADMIN_PASSWORD") or ""
    if not username or not password:
        raise HTTPException(
            status_code=503,
            detail="Admin credentials are not configured. Set ADMIN_USERNAME and ADMIN_PASSWORD in backend/.env",
        )
    return username, password


def _get_signing_secret() -> bytes:
    secret = (os.getenv("ADMIN_AUTH_SECRET") or "").strip() or _FALLBACK_SECRET
    return secret.encode("utf-8")


def verify_admin_credentials(username: str, password: str) -> bool:
    expected_user, expected_pass = get_admin_credentials()
    user_ok = hmac.compare_digest(username.strip(), expected_user)
    pass_ok = hmac.compare_digest(password, expected_pass)
    return user_ok and pass_ok


def create_admin_token(username: str, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> str:
    payload: dict[str, Any] = {
        "sub": username,
        "exp": int(time.time()) + ttl_seconds,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    encoded = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_get_signing_secret(), encoded.encode("ascii"), hashlib.sha256).digest()
    sig_encoded = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
    return f"{encoded}.{sig_encoded}"


def verify_admin_token(token: str | None) -> str | None:
    if not token or "." not in token:
        return None
    encoded, sig_encoded = token.split(".", 1)
    expected_sig = hmac.new(
        _get_signing_secret(), encoded.encode("ascii"), hashlib.sha256
    ).digest()
    expected_sig_encoded = base64.urlsafe_b64encode(expected_sig).decode("ascii").rstrip("=")
    if not hmac.compare_digest(sig_encoded, expected_sig_encoded):
        return None
    try:
        padded = encoded + "=" * (-len(encoded) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        username = payload.get("sub")
        return str(username) if username else None
    except (ValueError, TypeError, json.JSONDecodeError):
        return None


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def require_admin(
    authorization: str | None = Header(default=None),
    admin_token: str | None = Cookie(default=None, alias=TOKEN_COOKIE_NAME),
) -> str:
    token = _extract_bearer_token(authorization) or admin_token
    username = verify_admin_token(token)
    if not username:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    return username

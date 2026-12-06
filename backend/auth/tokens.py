from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import bcrypt
import jwt

from backend.config import get_settings


class TokenError(ValueError):
    """Raised when JWT decoding or validation fails."""


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def hash_ip(ip_address: str | None) -> str | None:
    if not ip_address:
        return None
    secret = get_settings().app_secret_key.encode("utf-8")
    return hashlib.sha256(secret + ip_address.encode("utf-8")).hexdigest()[:32]


def create_access_token(
    user_id: int,
    system_role: str,
    token_scope: Literal["player", "admin"] = "player",
    expires_minutes: int | None = None,
) -> tuple[str, datetime]:
    settings = get_settings()
    if expires_minutes is None:
        expires_minutes = (
            settings.admin_access_token_expire_minutes
            if token_scope == "admin"
            else settings.access_token_expire_minutes
        )
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expires_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": system_role,
        "scope": token_scope,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": str(uuid.uuid4()),
    }
    token = jwt.encode(payload, settings.access_token_secret, algorithm="HS256")
    return token, exp


def decode_access_token(token: str, expected_scope: Literal["player", "admin"] | None = None) -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.access_token_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid or expired access token") from exc

    if expected_scope and payload.get("scope") != expected_scope:
        raise TokenError("Token scope mismatch")
    if not payload.get("sub"):
        raise TokenError("Missing subject in token")
    return payload

from __future__ import annotations

from typing import Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.tokens import TokenError, decode_access_token, hash_ip
from backend.db import get_db
from backend.models.audit import AdminAuditLog
from backend.models.enums import ADMIN_ROLES, SystemRole, UserStatus
from backend.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)

# Granular permission mapping by SystemRole
ROLE_PERMISSIONS: dict[SystemRole, set[str]] = {
    SystemRole.SUPER_ADMIN: {
        "dashboard:read",
        "games:read",
        "games:moderate",
        "games:view_exact_coords",
        "areas:read",
        "areas:write",
        "configs:read",
        "configs:write",
        "configs:apply_active",
        "users:read",
        "users:moderate",
        "users:ban",
        "rooms:read",
        "rooms:moderate",
        "notifications:read",
        "notifications:write",
        "analytics:read",
        "security:read",
        "security:write",
        "health:read",
        "admins:read",
        "admins:write",
        "settings:read",
        "settings:write",
        "audit:read",
    },
    SystemRole.ADMIN: {
        "dashboard:read",
        "games:read",
        "games:moderate",
        "games:view_exact_coords",
        "areas:read",
        "areas:write",
        "configs:read",
        "configs:write",
        "configs:apply_active",
        "users:read",
        "users:moderate",
        "users:ban",
        "rooms:read",
        "rooms:moderate",
        "notifications:read",
        "notifications:write",
        "analytics:read",
        "security:read",
        "security:write",
        "health:read",
        "audit:read",
    },
    SystemRole.MODERATOR: {
        "dashboard:read",
        "games:read",
        "games:moderate",
        "areas:read",
        "configs:read",
        "users:read",
        "users:moderate",
        "rooms:read",
        "rooms:moderate",
        "security:read",
        "security:write",
        "audit:read",
    },
    SystemRole.SUPPORT: {
        "dashboard:read",
        "games:read",
        "areas:read",
        "configs:read",
        "users:read",
        "rooms:read",
        "analytics:read",
        "security:read",
        "audit:read",
    },
    SystemRole.PLAYER: set(),
}


def has_permission(role_value: str, permission: str) -> bool:
    try:
        role = SystemRole(role_value)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(role, set())


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (TokenError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token") from exc

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if user.status in (UserStatus.BANNED.value, UserStatus.DELETED.value):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")
    return user


async def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Admin authentication required")
    try:
        payload = decode_access_token(credentials.credentials, expected_scope="admin")
        user_id = int(payload["sub"])
    except (TokenError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired admin token") from exc

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or user.system_role not in {r.value for r in ADMIN_ROLES}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    if user.status in (UserStatus.BANNED.value, UserStatus.SUSPENDED.value, UserStatus.DELETED.value):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin account is inactive")
    return user


def require_permission(permission: str):
    async def _checker(admin: User = Depends(get_current_admin)) -> User:
        if not has_permission(admin.system_role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission}",
            )
        return admin

    return _checker


async def write_audit_log(
    db: AsyncSession,
    admin_user_id: int,
    action: str,
    resource_type: str,
    resource_id: str,
    before_value: dict[str, Any] | None = None,
    after_value: dict[str, Any] | None = None,
    reason: str | None = None,
    request: Request | None = None,
    metadata: dict[str, Any] | None = None,
) -> AdminAuditLog:
    client_ip = request.client.host if request and request.client else None
    entry = AdminAuditLog(
        admin_user_id=admin_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        before_value=before_value,
        after_value=after_value,
        reason=reason,
        ip_hash=hash_ip(client_ip),
        metadata_json=metadata or {},
    )
    db.add(entry)
    await db.flush()
    return entry

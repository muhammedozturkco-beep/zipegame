from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.rbac import get_current_user, write_audit_log
from backend.auth.telegram import TelegramAuthError, verify_telegram_init_data
from backend.auth.tokens import create_access_token, verify_password
from backend.config import get_settings
from backend.db import get_db
from backend.models.enums import ADMIN_ROLES, SystemRole, UserStatus
from backend.models.room import Room, RoomPlayer
from backend.models.user import AbuseReport, DataExportRequest, User
from backend.redis_store import get_ephemeral_store
from backend.schemas.common import (
    AdminLoginRequest,
    AuthTokenResponse,
    DevLoginRequest,
    TelegramAuthRequest,
    UserSummary,
)

router = APIRouter(tags=["Auth & Profile"])


def _to_user_summary(user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        telegram_id=user.telegram_id,
        username=user.username,
        display_name=user.display_name,
        system_role=user.system_role,
        status=user.status,
        risk_score=user.risk_score,
        warning_count=user.warning_count,
        privacy_accepted_at=user.privacy_accepted_at,
        created_at=user.created_at,
        last_seen_at=user.last_seen_at,
    )


@router.post("/api/auth/telegram", response_model=AuthTokenResponse)
async def auth_telegram(
    body: TelegramAuthRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    settings = get_settings()
    store = get_ephemeral_store()
    ip = request.client.host if request.client else "unknown"
    if not await store.check_rate_limit(f"auth_tg:{ip}", limit=30, window_seconds=60):
        raise HTTPException(status_code=429, detail="Cok fazla dogrulama denemesi.")

    try:
        tg_payload = verify_telegram_init_data(
            init_data=body.init_data,
            bot_token=settings.telegram_bot_token,
            max_age_seconds=settings.telegram_init_data_max_age_seconds,
        )
    except TelegramAuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    res = await db.execute(select(User).where(User.telegram_id == tg_payload.telegram_id))
    user = res.scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if not user:
        user = User(
            telegram_id=tg_payload.telegram_id,
            username=tg_payload.username,
            display_name=tg_payload.display_name,
            system_role=SystemRole.PLAYER.value,
            status=UserStatus.ACTIVE.value,
            last_seen_at=now,
        )
        db.add(user)
    else:
        if user.status in (UserStatus.BANNED.value, UserStatus.DELETED.value):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Hesap kullanim disi.")
        if user.status == UserStatus.SUSPENDED.value and user.banned_until:
            bu = user.banned_until.replace(tzinfo=timezone.utc) if user.banned_until.tzinfo is None else user.banned_until
            if bu > now:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Hesabiniz gecici olarak askiya alindi.")
            user.status = UserStatus.ACTIVE.value
            user.banned_until = None
        user.username = tg_payload.username
        user.display_name = tg_payload.display_name
        user.last_seen_at = now

    await db.commit()
    await db.refresh(user)
    token, exp = create_access_token(user.id, user.system_role, token_scope="player")
    return AuthTokenResponse(access_token=token, expires_at=exp, user=_to_user_summary(user))


@router.post("/api/auth/dev-login", response_model=AuthTokenResponse)
async def dev_login(
    body: DevLoginRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    """Authorized development-only login when DEBUG_MODE=true and APP_ENV != production."""
    settings = get_settings()
    if not settings.is_mock_gps_allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Gelistirme girisi yalnizca DEBUG_MODE acikken kullanilabilir.")

    res = await db.execute(select(User).where(User.telegram_id == body.telegram_id))
    user = res.scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if not user:
        user = User(
            telegram_id=body.telegram_id,
            username=body.username,
            display_name=body.display_name,
            system_role=SystemRole.PLAYER.value,
            status=UserStatus.ACTIVE.value,
            last_seen_at=now,
        )
        db.add(user)
    else:
        user.display_name = body.display_name
        if body.username is not None:
            user.username = body.username
        user.last_seen_at = now

    await db.commit()
    await db.refresh(user)
    token, exp = create_access_token(user.id, user.system_role, token_scope="player")
    return AuthTokenResponse(access_token=token, expires_at=exp, user=_to_user_summary(user))


@router.post("/api/auth/admin/login", response_model=AuthTokenResponse)
async def admin_login(
    body: AdminLoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    store = get_ephemeral_store()
    ip = request.client.host if request.client else "unknown"
    if not await store.check_rate_limit(f"admin_login:{ip}", limit=15, window_seconds=60):
        raise HTTPException(status_code=429, detail="Cok fazla yonetici giris denemesi.")

    res = await db.execute(select(User).where(User.admin_username == body.username))
    user = res.scalar_one_or_none()
    if not user or not user.password_hash or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Kullanici adi veya parola hatali.")

    if user.system_role not in {r.value for r in ADMIN_ROLES}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Yonetici yetkisi bulunmuyor.")

    if user.status in (UserStatus.BANNED.value, UserStatus.SUSPENDED.value, UserStatus.DELETED.value):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Yonetici hesabi aktif degil.")

    user.last_seen_at = datetime.now(timezone.utc)
    await write_audit_log(
        db,
        admin_user_id=user.id,
        action="ADMIN_LOGIN",
        resource_type="user",
        resource_id=str(user.id),
        request=request,
    )
    await db.commit()
    await db.refresh(user)

    token, exp = create_access_token(user.id, user.system_role, token_scope="admin")
    return AuthTokenResponse(access_token=token, expires_at=exp, user=_to_user_summary(user))


@router.get("/api/me")
async def get_me(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    # Include user's recent rooms/games summary without raw coordinates
    rp_res = await db.execute(
        select(RoomPlayer, Room)
        .join(Room, Room.id == RoomPlayer.room_id)
        .where(RoomPlayer.user_id == user.id)
        .order_by(RoomPlayer.joined_at.desc())
        .limit(10)
    )
    recent_rooms = [
        {
            "room_id": r.id,
            "code": r.code,
            "title": r.title,
            "game_mode": r.game_mode,
            "status": r.status,
            "role": rp.role,
            "player_status": rp.player_status,
            "catches_count": rp.catches_count,
            "joined_at": rp.joined_at.isoformat(),
        }
        for rp, r in rp_res.all()
    ]
    settings = get_settings()
    return {
        "user": _to_user_summary(user).model_dump(mode="json"),
        "recent_rooms": recent_rooms,
        "client_config": {
            "debug_mode": settings.is_mock_gps_allowed,
            "map_tile_url": settings.map_tile_url,
            "map_tile_attribution": settings.map_tile_attribution,
        },
    }


@router.post("/api/me/privacy")
async def accept_privacy(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    user.privacy_accepted_at = datetime.now(timezone.utc)
    await db.commit()
    return {"accepted": True, "privacy_accepted_at": user.privacy_accepted_at.isoformat()}


@router.post("/api/me/data-request")
async def create_data_request(
    request_type: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    req_upper = request_type.upper()
    if req_upper not in ("EXPORT", "DELETE"):
        raise HTTPException(status_code=400, detail="Gecersiz veri talebi turu.")
    req = DataExportRequest(user_id=user.id, request_type=req_upper, status="PENDING")
    db.add(req)
    await db.commit()
    await db.refresh(req)
    return {"id": req.id, "request_type": req.request_type, "status": req.status}


@router.post("/api/reports")
async def submit_abuse_report(
    target_user_id: int,
    category: str,
    description: str,
    room_id: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if target_user_id == user.id:
        raise HTTPException(status_code=400, detail="Kendinizi sikayet edemezsiniz.")
    report = AbuseReport(
        reporter_user_id=user.id,
        target_user_id=target_user_id,
        room_id=room_id,
        category=category[:64],
        description=description[:500],
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return {"id": report.id, "status": report.status}

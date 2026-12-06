from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import psutil
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.rbac import has_permission, require_permission, write_audit_log
from backend.auth.tokens import hash_password
from backend.config import get_settings
from backend.db import get_db
from backend.game.config import GameConfigSettings
from backend.game.geo import has_self_intersection, point_in_area_geometry, polygon_area_sq_meters
from backend.game.state_machine import assert_transition
from backend.models.area import GameArea
from backend.models.audit import AdminAuditLog, NotificationTemplate, SystemSetting
from backend.models.enums import (
    ADMIN_ROLES,
    LIVE_GAME_STATUSES,
    AreaType,
    GameStatus,
    GeometryType,
    PlayerRole,
    PlayerStatus,
    SystemRole,
    TeamType,
    UserStatus,
)
from backend.models.game import Game, GameEvent
from backend.models.game_config import GameConfig, GameConfigVersion
from backend.models.room import Room, RoomPlayer
from backend.models.user import AbuseReport, DataExportRequest, User
from backend.realtime.broadcaster import get_broadcaster
from backend.redis_store import get_ephemeral_store
from backend.schemas.common import (
    AdminActionReasonRequest,
    AdminCreateOperatorRequest,
    AdminRoleUpdateRequest,
    AdminUserModerationRequest,
    AreaCreateRequest,
    AreaUpdateRequest,
    GameConfigCreateRequest,
    GameConfigUpdateRequest,
)
from backend.services.room_service import build_room_snapshot

router = APIRouter(prefix="/api/admin", tags=["Administration"])


@router.get("/dashboard")
async def admin_dashboard(
    _admin: User = Depends(require_permission("dashboard:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    t0 = time.perf_counter()
    now = datetime.now(timezone.utc)
    yesterday = now - timedelta(hours=24)
    online_cutoff = now - timedelta(minutes=5)

    total_users = (await db.execute(select(func.count(User.id)).where(User.status != UserStatus.DELETED.value))).scalar() or 0
    online_players = (await db.execute(select(func.count(User.id)).where(User.last_seen_at >= online_cutoff))).scalar() or 0
    active_rooms = (
        await db.execute(
            select(func.count(Room.id)).where(
                Room.status.in_([GameStatus.LOBBY.value, GameStatus.COUNTDOWN.value, GameStatus.HIDING.value, GameStatus.ACTIVE.value, GameStatus.PAUSED.value])
            )
        )
    ).scalar() or 0
    live_games = (
        await db.execute(select(func.count(Game.id)).where(Game.status.in_([s.value for s in LIVE_GAME_STATUSES])))
    ).scalar() or 0
    games_24h = (await db.execute(select(func.count(Game.id)).where(Game.started_at >= yesterday))).scalar() or 0

    all_finished_games = list(
        (await db.execute(select(Game).where(Game.status.in_([GameStatus.FINISHED.value, GameStatus.ABORTED.value, GameStatus.CANCELLED.value])))).scalars().all()
    )
    completed_count = sum(1 for g in all_finished_games if g.status == GameStatus.FINISHED.value)
    completion_rate = round((completed_count / len(all_finished_games)) * 100.0, 1) if all_finished_games else 0.0

    durations = []
    for g in all_finished_games:
        if g.finished_at and g.started_at:
            fa = g.finished_at.replace(tzinfo=timezone.utc) if g.finished_at.tzinfo is None else g.finished_at
            sa = g.started_at.replace(tzinfo=timezone.utc) if g.started_at.tzinfo is None else g.started_at
            durations.append(max(0.0, (fa - sa).total_seconds() / 60.0))
    avg_duration_min = round(sum(durations) / len(durations), 1) if durations else 0.0

    open_reports = (await db.execute(select(func.count(AbuseReport.id)).where(AbuseReport.status == "OPEN"))).scalar() or 0
    high_risk_users = (await db.execute(select(func.count(User.id)).where(User.risk_score >= 3.0))).scalar() or 0

    broadcaster = get_broadcaster()
    db_ms = round((time.perf_counter() - t0) * 1000, 2)

    return {
        "metrics": {
            "total_users": total_users,
            "online_players": online_players,
            "active_rooms": active_rooms,
            "live_games": live_games,
            "games_last_24h": games_24h,
            "completion_rate_percent": completion_rate,
            "avg_game_duration_minutes": avg_duration_min,
            "ws_connections": broadcaster.connection_count(),
            "server_latency_ms": db_ms,
            "warnings_and_alerts": open_reports + high_risk_users,
        }
    }


@router.get("/games")
async def list_games(
    active_only: bool = Query(default=False),
    _admin: User = Depends(require_permission("games:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = (
        select(Game, Room, GameArea)
        .join(Room, Room.id == Game.room_id)
        .join(GameArea, GameArea.id == Room.area_id)
        .order_by(Game.started_at.desc())
        .limit(100)
    )
    if active_only:
        stmt = stmt.where(Game.status.in_([s.value for s in LIVE_GAME_STATUSES]))

    rows = list((await db.execute(stmt)).all())
    items = []
    for g, r, a in rows:
        players = list((await db.execute(select(RoomPlayer).where(RoomPlayer.room_id == r.id))).scalars().all())
        role_counts = {
            "seekers": sum(1 for p in players if p.role == PlayerRole.SEEKER.value),
            "hiders": sum(1 for p in players if p.role == PlayerRole.HIDER.value),
            "spectators": sum(1 for p in players if p.role == PlayerRole.SPECTATOR.value),
            "disconnected": sum(1 for p in players if not p.is_connected and p.player_status == PlayerStatus.ACTIVE.value),
        }
        items.append(
            {
                "game_id": g.id,
                "room_id": r.id,
                "room_code": r.code,
                "room_title": r.title,
                "game_mode": g.game_mode,
                "status": g.status,
                "area_id": a.id,
                "area_name": a.name,
                "player_count": len(players),
                "role_counts": role_counts,
                "started_at": g.started_at.isoformat(),
                "phase_ends_at": g.phase_ends_at.isoformat() if g.phase_ends_at else None,
                "finished_at": g.finished_at.isoformat() if g.finished_at else None,
                "winner_team": g.winner_team,
                "finish_reason": g.finish_reason,
                "admin_notes": r.admin_notes,
            }
        )
    return {"games": items}


@router.get("/games/{game_id}/snapshot")
async def get_admin_game_snapshot(
    game_id: str,
    request: Request,
    exact_coords: bool = Query(default=False),
    admin: User = Depends(require_permission("games:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(select(Game).where(Game.id == game_id))
    game = res.scalar_one_or_none()
    if not game:
        raise HTTPException(status_code=404, detail="Oyun bulunamadi.")
    room_res = await db.execute(select(Room).where(Room.id == game.room_id))
    room = room_res.scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Oda bulunamadi.")

    if exact_coords:
        if not has_permission(admin.system_role, "games:view_exact_coords"):
            raise HTTPException(status_code=403, detail="Tam koordinat erisimi icin yetkiniz yok.")
        await write_audit_log(
            db,
            admin_user_id=admin.id,
            action="VIEW_EXACT_GAME_COORDINATES",
            resource_type="game",
            resource_id=game.id,
            reason="Canli oyun izleme tam koordinat talebi",
            request=request,
        )
        await db.commit()

    store = get_ephemeral_store()
    return await build_room_snapshot(
        db,
        store,
        room,
        viewer_user_id=admin.id,
        is_admin=True,
        admin_exact=exact_coords,
    )


@router.post("/games/{game_id}/pause")
async def admin_pause_game(
    game_id: str,
    body: AdminActionReasonRequest,
    request: Request,
    admin: User = Depends(require_permission("games:moderate")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    game = (await db.execute(select(Game).where(Game.id == game_id))).scalar_one_or_none()
    if not game:
        raise HTTPException(status_code=404, detail="Oyun bulunamadi.")
    room = (await db.execute(select(Room).where(Room.id == game.room_id))).scalar_one_or_none()
    prev_status = game.status
    try:
        assert_transition(game.status, GameStatus.PAUSED)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    runtime = dict(game.runtime_state_json or {})
    runtime["paused_from_status"] = game.status
    game.runtime_state_json = runtime
    game.status = GameStatus.PAUSED.value
    game.paused_at = datetime.now(timezone.utc)
    if room:
        room.status = GameStatus.PAUSED.value

    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_PAUSE_GAME",
        resource_type="game",
        resource_id=game.id,
        before_value={"status": prev_status},
        after_value={"status": game.status},
        reason=body.reason or "Yonetici mudahalesi",
        request=request,
    )
    await db.commit()
    await get_broadcaster().broadcast_room_event(
        game.room_id,
        "game:paused",
        {"game_id": game.id, "by": "ADMIN", "reason": body.reason},
    )
    return {"game_id": game.id, "status": game.status}


@router.post("/games/{game_id}/resume")
async def admin_resume_game(
    game_id: str,
    body: AdminActionReasonRequest,
    request: Request,
    admin: User = Depends(require_permission("games:moderate")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    game = (await db.execute(select(Game).where(Game.id == game_id))).scalar_one_or_none()
    if not game or game.status != GameStatus.PAUSED.value:
        raise HTTPException(status_code=400, detail="Oyun duraklatilmis durumda degil.")
    room = (await db.execute(select(Room).where(Room.id == game.room_id))).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if game.paused_at:
        pa = game.paused_at.replace(tzinfo=timezone.utc) if game.paused_at.tzinfo is None else game.paused_at
        paused_sec = int(max(0, (now - pa).total_seconds()))
        game.total_paused_seconds += paused_sec
        if game.phase_ends_at:
            pe = game.phase_ends_at.replace(tzinfo=timezone.utc) if game.phase_ends_at.tzinfo is None else game.phase_ends_at
            game.phase_ends_at = pe + timedelta(seconds=paused_sec)

    resume_to = (game.runtime_state_json or {}).get("paused_from_status", GameStatus.ACTIVE.value)
    if resume_to not in (GameStatus.HIDING.value, GameStatus.ACTIVE.value):
        resume_to = GameStatus.ACTIVE.value
    game.status = resume_to
    game.paused_at = None
    if room:
        room.status = resume_to

    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_RESUME_GAME",
        resource_type="game",
        resource_id=game.id,
        before_value={"status": GameStatus.PAUSED.value},
        after_value={"status": resume_to},
        reason=body.reason or "Yonetici devam ettirdi",
        request=request,
    )
    await db.commit()
    await get_broadcaster().broadcast_room_event(
        game.room_id,
        "game:resumed",
        {
            "game_id": game.id,
            "status": game.status,
            "phase_ends_at": game.phase_ends_at.isoformat() if game.phase_ends_at else None,
        },
    )
    return {"game_id": game.id, "status": game.status}


@router.post("/games/{game_id}/finish")
async def admin_finish_game(
    game_id: str,
    body: AdminActionReasonRequest,
    request: Request,
    admin: User = Depends(require_permission("games:moderate")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    game = (await db.execute(select(Game).where(Game.id == game_id))).scalar_one_or_none()
    if not game:
        raise HTTPException(status_code=404, detail="Oyun bulunamadi.")
    room = (await db.execute(select(Room).where(Room.id == game.room_id))).scalar_one_or_none()
    prev_status = game.status
    try:
        assert_transition(game.status, GameStatus.ABORTED)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    game.status = GameStatus.ABORTED.value
    game.finished_at = datetime.now(timezone.utc)
    game.finish_reason = "ADMIN_TERMINATED"
    if room:
        room.status = GameStatus.ABORTED.value

    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_ABORT_GAME",
        resource_type="game",
        resource_id=game.id,
        before_value={"status": prev_status},
        after_value={"status": game.status},
        reason=body.reason or "Yonetici tarafindan sonlandirildi",
        request=request,
    )
    await db.commit()
    await get_ephemeral_store().clear_room_locations(game.room_id)
    await get_broadcaster().broadcast_room_event(
        game.room_id,
        "game:finished",
        {"winner_team": None, "finish_reason": "ADMIN_TERMINATED", "reason": body.reason},
    )
    return {"game_id": game.id, "status": game.status}


@router.post("/rooms/{room_id}/players/{target_user_id}/spectate")
async def admin_move_player_to_spectator(
    room_id: str,
    target_user_id: int,
    body: AdminActionReasonRequest,
    request: Request,
    admin: User = Depends(require_permission("rooms:moderate")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rp = (
        await db.execute(select(RoomPlayer).where(RoomPlayer.room_id == room_id, RoomPlayer.user_id == target_user_id))
    ).scalar_one_or_none()
    if not rp:
        raise HTTPException(status_code=404, detail="Odada oyuncu bulunamadi.")
    before = {"role": rp.role, "player_status": rp.player_status}
    rp.role = PlayerRole.SPECTATOR.value
    rp.team = TeamType.NONE.value
    rp.player_status = PlayerStatus.SPECTATING.value
    await get_ephemeral_store().delete_location(room_id, target_user_id)
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_MOVE_TO_SPECTATOR",
        resource_type="room_player",
        resource_id=f"{room_id}:{target_user_id}",
        before_value=before,
        after_value={"role": rp.role, "player_status": rp.player_status},
        reason=body.reason,
        request=request,
    )
    await db.commit()
    await get_broadcaster().broadcast_room_event(
        room_id,
        "player:role_changed",
        {"user_id": target_user_id, "role": rp.role, "player_status": rp.player_status},
    )
    return {"updated": True}


@router.post("/rooms/{room_id}/players/{target_user_id}/kick")
async def admin_kick_player(
    room_id: str,
    target_user_id: int,
    body: AdminActionReasonRequest,
    request: Request,
    admin: User = Depends(require_permission("rooms:moderate")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rp = (
        await db.execute(select(RoomPlayer).where(RoomPlayer.room_id == room_id, RoomPlayer.user_id == target_user_id))
    ).scalar_one_or_none()
    if not rp:
        raise HTTPException(status_code=404, detail="Odada oyuncu bulunamadi.")
    rp.player_status = PlayerStatus.KICKED.value
    rp.is_connected = False
    await get_ephemeral_store().delete_location(room_id, target_user_id)
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_KICK_PLAYER",
        resource_type="room_player",
        resource_id=f"{room_id}:{target_user_id}",
        reason=body.reason,
        request=request,
    )
    await db.commit()
    await get_broadcaster().broadcast_room_event(room_id, "player:left", {"user_id": target_user_id, "kicked": True})
    return {"kicked": True}


@router.post("/rooms/{room_id}/note")
async def admin_set_room_note(
    room_id: str,
    note: str,
    request: Request,
    admin: User = Depends(require_permission("rooms:moderate")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    room = (await db.execute(select(Room).where(Room.id == room_id))).scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Oda bulunamadi.")
    before = {"admin_notes": room.admin_notes}
    room.admin_notes = note[:1000]
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_UPDATE_ROOM_NOTE",
        resource_type="room",
        resource_id=room.id,
        before_value=before,
        after_value={"admin_notes": room.admin_notes},
        request=request,
    )
    await db.commit()
    return {"room_id": room.id, "admin_notes": room.admin_notes}


# ---- Map & Game Area Editor ----

async def _validate_area_geometry(db: AsyncSession, body_geom_type: str, geom_json: dict, area_type: str, parent_id: int | None, center_lat: float, center_lng: float, radius_meters: float | None) -> None:
    if body_geom_type == GeometryType.POLYGON.value:
        coords = geom_json.get("coordinates") or []
        if not coords or not coords[0] or len(coords[0]) < 3:
            raise HTTPException(status_code=400, detail="Poligon en az 3 kose noktasina sahip olmalidir.")
        ring = coords[0]
        if has_self_intersection(ring):
            raise HTTPException(status_code=400, detail="Kendini kesen gecersiz poligon reddedildi.")
        area_m2 = polygon_area_sq_meters(ring)
        if area_m2 < 200.0:
            raise HTTPException(status_code=400, detail="Oyun alani minimum boyut esiginin altinda (200 m2).")
        if area_m2 > 50_000_000.0:
            raise HTTPException(status_code=400, detail="Oyun alani maksimum boyut esigini asiyor.")

    if area_type == AreaType.NO_GO_ZONE.value and parent_id:
        parent = (await db.execute(select(GameArea).where(GameArea.id == parent_id))).scalar_one_or_none()
        if not parent:
            raise HTTPException(status_code=404, detail="Ust oyun alani bulunamadi.")
        # Check center/sample point is inside parent area
        inside = point_in_area_geometry(
            center_lat,
            center_lng,
            parent.geometry_type,
            parent.geometry_json,
            parent.center_lat,
            parent.center_lng,
            parent.radius_meters,
        )
        if not inside:
            raise HTTPException(status_code=400, detail="Yasak bolge ust oyun alani sinirlari icinde olmalidir.")


@router.get("/areas")
async def admin_list_areas(
    _admin: User = Depends(require_permission("areas:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    areas = list((await db.execute(select(GameArea).order_by(GameArea.id.asc()))).scalars().all())
    return {
        "areas": [
            {
                "id": a.id,
                "name": a.name,
                "description": a.description,
                "area_type": a.area_type,
                "geometry_type": a.geometry_type,
                "parent_area_id": a.parent_area_id,
                "geometry_json": a.geometry_json,
                "center_lat": a.center_lat,
                "center_lng": a.center_lng,
                "radius_meters": a.radius_meters,
                "is_active": a.is_active,
                "allowed_modes": a.allowed_modes,
                "min_players": a.min_players,
                "max_players": a.max_players,
                "active_from_time": a.active_from_time,
                "active_to_time": a.active_to_time,
                "created_at": a.created_at.isoformat(),
                "updated_at": a.updated_at.isoformat(),
            }
            for a in areas
        ]
    }


@router.post("/areas", status_code=status.HTTP_201_CREATED)
async def admin_create_area(
    body: AreaCreateRequest,
    request: Request,
    admin: User = Depends(require_permission("areas:write")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await _validate_area_geometry(
        db,
        body.geometry_type.value,
        body.geometry_json,
        body.area_type.value,
        body.parent_area_id,
        body.center_lat,
        body.center_lng,
        body.radius_meters,
    )
    area = GameArea(
        name=body.name,
        description=body.description,
        area_type=body.area_type.value,
        geometry_type=body.geometry_type.value,
        parent_area_id=body.parent_area_id,
        geometry_json=body.geometry_json,
        center_lat=body.center_lat,
        center_lng=body.center_lng,
        radius_meters=body.radius_meters,
        is_active=body.is_active,
        allowed_modes=[m.value for m in body.allowed_modes],
        min_players=body.min_players,
        max_players=body.max_players,
        active_from_time=body.active_from_time,
        active_to_time=body.active_to_time,
        created_by=admin.id,
    )
    db.add(area)
    await db.flush()
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_CREATE_AREA",
        resource_type="game_area",
        resource_id=str(area.id),
        after_value={"name": area.name, "area_type": area.area_type},
        request=request,
    )
    await db.commit()
    await db.refresh(area)
    return {"id": area.id, "name": area.name, "area_type": area.area_type}


@router.put("/areas/{area_id}")
async def admin_update_area(
    area_id: int,
    body: AreaUpdateRequest,
    request: Request,
    admin: User = Depends(require_permission("areas:write")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    area = (await db.execute(select(GameArea).where(GameArea.id == area_id))).scalar_one_or_none()
    if not area:
        raise HTTPException(status_code=404, detail="Alan bulunamadi.")

    g_type = body.geometry_type.value if body.geometry_type else area.geometry_type
    g_json = body.geometry_json if body.geometry_json is not None else area.geometry_json
    c_lat = body.center_lat if body.center_lat is not None else area.center_lat
    c_lng = body.center_lng if body.center_lng is not None else area.center_lng
    rad = body.radius_meters if body.radius_meters is not None else area.radius_meters
    await _validate_area_geometry(db, g_type, g_json, area.area_type, area.parent_area_id, c_lat, c_lng, rad)

    before = {"name": area.name, "is_active": area.is_active, "center_lat": area.center_lat, "center_lng": area.center_lng}
    if body.name is not None:
        area.name = body.name
    if body.description is not None:
        area.description = body.description
    area.geometry_type = g_type
    area.geometry_json = g_json
    area.center_lat = c_lat
    area.center_lng = c_lng
    area.radius_meters = rad
    if body.is_active is not None:
        area.is_active = body.is_active
    if body.allowed_modes is not None:
        area.allowed_modes = [m.value for m in body.allowed_modes]
    if body.min_players is not None:
        area.min_players = body.min_players
    if body.max_players is not None:
        area.max_players = body.max_players
    if body.active_from_time is not None:
        area.active_from_time = body.active_from_time
    if body.active_to_time is not None:
        area.active_to_time = body.active_to_time

    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_UPDATE_AREA",
        resource_type="game_area",
        resource_id=str(area.id),
        before_value=before,
        after_value={"name": area.name, "is_active": area.is_active, "center_lat": area.center_lat, "center_lng": area.center_lng},
        reason=body.reason,
        request=request,
    )
    await db.commit()
    return {"id": area.id, "updated": True}


@router.delete("/areas/{area_id}")
async def admin_delete_area(
    area_id: int,
    reason: str = Query(default="Yonetici sildi"),
    request: Request = None,
    admin: User = Depends(require_permission("areas:write")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    area = (await db.execute(select(GameArea).where(GameArea.id == area_id))).scalar_one_or_none()
    if not area:
        raise HTTPException(status_code=404, detail="Alan bulunamadi.")
    active_room = (
        await db.execute(
            select(Room).where(
                Room.area_id == area_id,
                Room.status.in_([GameStatus.LOBBY.value, GameStatus.COUNTDOWN.value, GameStatus.HIDING.value, GameStatus.ACTIVE.value]),
            )
        )
    ).scalar_one_or_none()
    if active_room:
        raise HTTPException(status_code=400, detail="Bu alanda aktif oda bulundugu icin silinemez. Once pasif yapin.")

    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_DELETE_AREA",
        resource_type="game_area",
        resource_id=str(area.id),
        before_value={"name": area.name, "area_type": area.area_type},
        reason=reason,
        request=request,
    )
    await db.delete(area)
    await db.commit()
    return {"deleted": True}


# ---- Game Configuration Center & Versioning ----

@router.get("/game-configs")
async def admin_list_configs(
    _admin: User = Depends(require_permission("configs:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    configs = list((await db.execute(select(GameConfig).order_by(GameConfig.id.asc()))).scalars().all())
    return {
        "configs": [
            {
                "id": c.id,
                "name": c.name,
                "slug": c.slug,
                "description": c.description,
                "version": c.version,
                "settings_json": c.settings_json,
                "locked_fields_json": c.locked_fields_json,
                "is_default": c.is_default,
                "is_active": c.is_active,
                "updated_at": c.updated_at.isoformat(),
            }
            for c in configs
        ]
    }


@router.get("/game-configs/{config_id}/versions")
async def admin_list_config_versions(
    config_id: int,
    _admin: User = Depends(require_permission("configs:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    versions = list(
        (
            await db.execute(
                select(GameConfigVersion)
                .where(GameConfigVersion.config_id == config_id)
                .order_by(GameConfigVersion.version.desc())
            )
        ).scalars().all()
    )
    return {
        "versions": [
            {
                "id": v.id,
                "version": v.version,
                "settings_json": v.settings_json,
                "change_summary": v.change_summary,
                "changed_by": v.changed_by,
                "created_at": v.created_at.isoformat(),
            }
            for v in versions
        ]
    }


@router.post("/game-configs", status_code=status.HTTP_201_CREATED)
async def admin_create_config(
    body: GameConfigCreateRequest,
    request: Request,
    admin: User = Depends(require_permission("configs:write")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    validated = GameConfigSettings.model_validate(body.settings_json).model_dump(mode="json")
    if body.is_default:
        all_cfgs = list((await db.execute(select(GameConfig))).scalars().all())
        for c in all_cfgs:
            c.is_default = False

    cfg = GameConfig(
        name=body.name,
        slug=body.slug,
        description=body.description,
        version=1,
        settings_json=validated,
        locked_fields_json=body.locked_fields_json,
        is_default=body.is_default,
        is_active=True,
        created_by=admin.id,
    )
    db.add(cfg)
    await db.flush()
    db.add(
        GameConfigVersion(
            config_id=cfg.id,
            version=1,
            settings_json=validated,
            change_summary="Yeni ayar profili olusturuldu.",
            changed_by=admin.id,
        )
    )
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_CREATE_GAME_CONFIG",
        resource_type="game_config",
        resource_id=str(cfg.id),
        after_value={"name": cfg.name, "version": 1},
        request=request,
    )
    await db.commit()
    return {"id": cfg.id, "version": cfg.version}


@router.put("/game-configs/{config_id}")
async def admin_update_config(
    config_id: int,
    body: GameConfigUpdateRequest,
    request: Request,
    admin: User = Depends(require_permission("configs:write")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    cfg = (await db.execute(select(GameConfig).where(GameConfig.id == config_id))).scalar_one_or_none()
    if not cfg:
        raise HTTPException(status_code=404, detail="Ayar profili bulunamadi.")

    validated = GameConfigSettings.model_validate(body.settings_json).model_dump(mode="json")
    before_snapshot = {"version": cfg.version, "settings_json": cfg.settings_json}

    if body.is_default:
        all_cfgs = list((await db.execute(select(GameConfig))).scalars().all())
        for c in all_cfgs:
            c.is_default = False
        cfg.is_default = True
    elif body.is_default is False:
        cfg.is_default = False

    if body.name is not None:
        cfg.name = body.name
    if body.description is not None:
        cfg.description = body.description
    if body.locked_fields_json is not None:
        cfg.locked_fields_json = body.locked_fields_json

    cfg.settings_json = validated
    cfg.version += 1

    db.add(
        GameConfigVersion(
            config_id=cfg.id,
            version=cfg.version,
            settings_json=validated,
            change_summary=body.change_summary,
            changed_by=admin.id,
        )
    )
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_UPDATE_GAME_CONFIG",
        resource_type="game_config",
        resource_id=str(cfg.id),
        before_value=before_snapshot,
        after_value={"version": cfg.version, "settings_json": validated},
        reason=body.reason or body.change_summary,
        request=request,
    )

    if body.apply_to_active_game_id:
        if not has_permission(admin.system_role, "configs:apply_active"):
            raise HTTPException(status_code=403, detail="Aktif oyuna ayar uygulama yetkiniz yok.")
        active_game = (await db.execute(select(Game).where(Game.id == body.apply_to_active_game_id))).scalar_one_or_none()
        if not active_game or active_game.status not in [s.value for s in LIVE_GAME_STATUSES]:
            raise HTTPException(status_code=400, detail="Hedef aktif oyun bulunamadi.")
        old_snap = active_game.config_snapshot
        active_game.config_snapshot = validated
        active_game.config_version = cfg.version
        await write_audit_log(
            db,
            admin_user_id=admin.id,
            action="ADMIN_APPLY_CONFIG_TO_ACTIVE_GAME",
            resource_type="game",
            resource_id=active_game.id,
            before_value={"config_version": active_game.config_version, "snapshot": old_snap},
            after_value={"config_version": cfg.version, "snapshot": validated},
            reason=body.reason or "Aktif oyuna yonetici karariyla uygulandi",
            request=request,
        )
        await get_broadcaster().broadcast_room_event(
            active_game.room_id,
            "game:config_updated",
            {"config_version": cfg.version, "config_snapshot": validated},
        )

    await db.commit()
    return {"id": cfg.id, "version": cfg.version, "updated": True}


# ---- Users & Moderation ----

@router.get("/users")
async def admin_list_users(
    q: str = Query(default=""),
    _admin: User = Depends(require_permission("users:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(User).order_by(User.last_seen_at.desc()).limit(200)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = select(User).where((User.display_name.ilike(like)) | (User.username.ilike(like))).limit(200)
    users = list((await db.execute(stmt)).scalars().all())
    return {
        "users": [
            {
                "id": u.id,
                "telegram_id": u.telegram_id,
                "username": u.username,
                "display_name": u.display_name,
                "system_role": u.system_role,
                "status": u.status,
                "risk_score": u.risk_score,
                "warning_count": u.warning_count,
                "ban_reason": u.ban_reason,
                "banned_until": u.banned_until.isoformat() if u.banned_until else None,
                "created_at": u.created_at.isoformat(),
                "last_seen_at": u.last_seen_at.isoformat(),
            }
            for u in users
        ]
    }


@router.post("/users/{user_id}/moderate")
async def admin_moderate_user(
    user_id: int,
    body: AdminUserModerationRequest,
    request: Request,
    admin: User = Depends(require_permission("users:moderate")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if body.action == "BAN" and not has_permission(admin.system_role, "users:ban"):
        raise HTTPException(status_code=403, detail="Kalici engelleme icin yetkiniz yok.")

    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="Kullanici bulunamadi.")
    if target.system_role == SystemRole.SUPER_ADMIN.value and admin.id != target.id:
        raise HTTPException(status_code=403, detail="Super Admin hesabina islem yapilamaz.")

    before = {"status": target.status, "warning_count": target.warning_count, "ban_reason": target.ban_reason}
    if body.action == "WARN":
        target.warning_count += 1
        if target.status == UserStatus.ACTIVE.value:
            target.status = UserStatus.WARNED.value
    elif body.action == "SUSPEND":
        target.status = UserStatus.SUSPENDED.value
        target.ban_reason = body.reason
        target.banned_until = datetime.now(timezone.utc) + timedelta(hours=body.duration_hours or 24)
    elif body.action == "BAN":
        target.status = UserStatus.BANNED.value
        target.ban_reason = body.reason
        target.banned_until = None
    elif body.action in ("UNBAN", "ACTIVATE"):
        target.status = UserStatus.ACTIVE.value
        target.ban_reason = None
        target.banned_until = None

    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action=f"ADMIN_USER_{body.action}",
        resource_type="user",
        resource_id=str(target.id),
        before_value=before,
        after_value={"status": target.status, "warning_count": target.warning_count, "ban_reason": target.ban_reason},
        reason=body.reason,
        request=request,
    )
    await db.commit()
    return {"user_id": target.id, "status": target.status}


@router.get("/users/{user_id}/export")
async def admin_export_user_data(
    user_id: int,
    request: Request,
    admin: User = Depends(require_permission("users:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="Kullanici bulunamadi.")

    participations = list((await db.execute(select(RoomPlayer).where(RoomPlayer.user_id == user_id))).scalars().all())
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="KVKK_USER_DATA_EXPORT",
        resource_type="user",
        resource_id=str(user_id),
        request=request,
    )
    await db.commit()
    return {
        "user": {
            "id": user.id,
            "telegram_id": user.telegram_id,
            "username": user.username,
            "display_name": user.display_name,
            "status": user.status,
            "created_at": user.created_at.isoformat(),
            "last_seen_at": user.last_seen_at.isoformat(),
        },
        "game_participations": [
            {
                "room_id": p.room_id,
                "role": p.role,
                "player_status": p.player_status,
                "catches_count": p.catches_count,
                "joined_at": p.joined_at.isoformat(),
            }
            for p in participations
        ],
    }


@router.post("/users/{user_id}/anonymize")
async def admin_anonymize_user(
    user_id: int,
    body: AdminActionReasonRequest,
    request: Request,
    admin: User = Depends(require_permission("users:ban")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="Kullanici bulunamadi.")
    user.telegram_id = None
    user.username = None
    user.display_name = f"Silinmis Kullanici #{user.id}"
    user.status = UserStatus.DELETED.value
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="KVKK_USER_ANONYMIZE",
        resource_type="user",
        resource_id=str(user.id),
        reason=body.reason or "KVKK silme talebi",
        request=request,
    )
    await db.commit()
    return {"anonymized": True}


# ---- Rooms & Invites ----

@router.get("/rooms")
async def admin_list_rooms(
    _admin: User = Depends(require_permission("rooms:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = list(
        (
            await db.execute(
                select(Room, GameArea)
                .join(GameArea, GameArea.id == Room.area_id)
                .order_by(Room.created_at.desc())
                .limit(100)
            )
        ).all()
    )
    rooms_out = []
    for r, a in rows:
        count = (
            await db.execute(
                select(func.count(RoomPlayer.id)).where(
                    RoomPlayer.room_id == r.id,
                    RoomPlayer.player_status.notin_([PlayerStatus.LEFT.value, PlayerStatus.KICKED.value]),
                )
            )
        ).scalar() or 0
        rooms_out.append(
            {
                "id": r.id,
                "code": r.code,
                "title": r.title,
                "area_name": a.name,
                "game_mode": r.game_mode,
                "status": r.status,
                "player_count": count,
                "max_players": r.max_players,
                "created_at": r.created_at.isoformat(),
                "expires_at": r.expires_at.isoformat(),
            }
        )
    return {"rooms": rooms_out}


@router.post("/rooms/{room_id}/close")
async def admin_close_room(
    room_id: str,
    body: AdminActionReasonRequest,
    request: Request,
    admin: User = Depends(require_permission("rooms:moderate")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    room = (await db.execute(select(Room).where(Room.id == room_id))).scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Oda bulunamadi.")
    before = {"status": room.status}
    room.status = GameStatus.CANCELLED.value
    await get_ephemeral_store().clear_room_locations(room.id)
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_CLOSE_ROOM",
        resource_type="room",
        resource_id=room.id,
        before_value=before,
        after_value={"status": room.status},
        reason=body.reason,
        request=request,
    )
    await db.commit()
    await get_broadcaster().broadcast_room_event(room.id, "game:finished", {"finish_reason": "ROOM_CLOSED_BY_ADMIN"})
    return {"closed": True}


# ---- Notifications, Security, Health, Operators, Settings, Audit ----

@router.get("/notifications")
async def admin_list_notifications(
    _admin: User = Depends(require_permission("notifications:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    tpls = list((await db.execute(select(NotificationTemplate).order_by(NotificationTemplate.id.asc()))).scalars().all())
    return {
        "templates": [
            {
                "id": t.id,
                "key": t.key,
                "title": t.title,
                "body_template": t.body_template,
                "channel": t.channel,
                "is_enabled": t.is_enabled,
                "updated_at": t.updated_at.isoformat(),
            }
            for t in tpls
        ]
    }


@router.put("/notifications/{template_id}")
async def admin_update_notification(
    template_id: int,
    title: str,
    body_template: str,
    is_enabled: bool,
    request: Request,
    admin: User = Depends(require_permission("notifications:write")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    tpl = (await db.execute(select(NotificationTemplate).where(NotificationTemplate.id == template_id))).scalar_one_or_none()
    if not tpl:
        raise HTTPException(status_code=404, detail="Bildirim sablonu bulunamadi.")
    before = {"title": tpl.title, "body_template": tpl.body_template, "is_enabled": tpl.is_enabled}
    tpl.title = title[:120]
    tpl.body_template = body_template[:1000]
    tpl.is_enabled = is_enabled
    tpl.updated_by = admin.id
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_UPDATE_NOTIFICATION_TEMPLATE",
        resource_type="notification_template",
        resource_id=str(tpl.id),
        before_value=before,
        after_value={"title": tpl.title, "is_enabled": tpl.is_enabled},
        request=request,
    )
    await db.commit()
    return {"updated": True}


@router.get("/security")
async def admin_security_overview(
    _admin: User = Depends(require_permission("security:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    reports = list((await db.execute(select(AbuseReport).order_by(AbuseReport.created_at.desc()).limit(100))).scalars().all())
    risky_users = list(
        (await db.execute(select(User).where(User.risk_score > 0).order_by(User.risk_score.desc()).limit(50))).scalars().all()
    )
    data_requests = list(
        (await db.execute(select(DataExportRequest).order_by(DataExportRequest.created_at.desc()).limit(50))).scalars().all()
    )
    return {
        "reports": [
            {
                "id": r.id,
                "reporter_user_id": r.reporter_user_id,
                "target_user_id": r.target_user_id,
                "room_id": r.room_id,
                "category": r.category,
                "description": r.description,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in reports
        ],
        "risk_users": [
            {
                "id": u.id,
                "display_name": u.display_name,
                "risk_score": u.risk_score,
                "warning_count": u.warning_count,
                "status": u.status,
            }
            for u in risky_users
        ],
        "data_requests": [
            {
                "id": d.id,
                "user_id": d.user_id,
                "request_type": d.request_type,
                "status": d.status,
                "created_at": d.created_at.isoformat(),
            }
            for d in data_requests
        ],
    }


@router.post("/security/reports/{report_id}/resolve")
async def admin_resolve_report(
    report_id: int,
    resolution_note: str,
    request: Request,
    admin: User = Depends(require_permission("security:write")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rep = (await db.execute(select(AbuseReport).where(AbuseReport.id == report_id))).scalar_one_or_none()
    if not rep:
        raise HTTPException(status_code=404, detail="Sikayet kaydi bulunamadi.")
    rep.status = "RESOLVED"
    rep.reviewed_by = admin.id
    rep.resolution_note = resolution_note[:500]
    rep.reviewed_at = datetime.now(timezone.utc)
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_RESOLVE_ABUSE_REPORT",
        resource_type="abuse_report",
        resource_id=str(rep.id),
        reason=resolution_note,
        request=request,
    )
    await db.commit()
    return {"resolved": True}


@router.get("/health")
async def admin_system_health(
    _admin: User = Depends(require_permission("health:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    t0 = time.perf_counter()
    await db.execute(text("SELECT 1"))
    db_ms = round((time.perf_counter() - t0) * 1000, 2)

    store = get_ephemeral_store()
    redis_ms = await store.ping_ms()
    proc = psutil.Process()
    mem = proc.memory_info()
    settings = get_settings()

    return {
        "status": "HEALTHY",
        "environment": settings.app_env,
        "debug_mode": settings.debug_mode,
        "mock_gps_allowed": settings.is_mock_gps_allowed,
        "db_latency_ms": db_ms,
        "ephemeral_store_latency_ms": redis_ms,
        "ws_connections": get_broadcaster().connection_count(),
        "process_memory_mb": round(mem.rss / (1024 * 1024), 2),
        "cpu_percent": psutil.cpu_percent(interval=None),
    }


@router.get("/operators")
async def admin_list_operators(
    _admin: User = Depends(require_permission("admins:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    ops = list(
        (
            await db.execute(
                select(User).where(User.system_role.in_([r.value for r in ADMIN_ROLES])).order_by(User.id.asc())
            )
        ).scalars().all()
    )
    return {
        "operators": [
            {
                "id": u.id,
                "admin_username": u.admin_username,
                "display_name": u.display_name,
                "system_role": u.system_role,
                "status": u.status,
                "last_seen_at": u.last_seen_at.isoformat(),
            }
            for u in ops
        ]
    }


@router.post("/operators", status_code=status.HTTP_201_CREATED)
async def admin_create_operator(
    body: AdminCreateOperatorRequest,
    request: Request,
    admin: User = Depends(require_permission("admins:write")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    existing = (await db.execute(select(User).where(User.admin_username == body.admin_username))).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=400, detail="Bu yonetici kullanici adi zaten kayitli.")

    op = User(
        admin_username=body.admin_username,
        display_name=body.display_name,
        password_hash=hash_password(body.password),
        system_role=body.system_role.value,
        status=UserStatus.ACTIVE.value,
    )
    db.add(op)
    await db.flush()
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_CREATE_OPERATOR",
        resource_type="user",
        resource_id=str(op.id),
        after_value={"admin_username": op.admin_username, "system_role": op.system_role},
        request=request,
    )
    await db.commit()
    return {"id": op.id, "admin_username": op.admin_username, "system_role": op.system_role}


@router.put("/operators/{user_id}/role")
async def admin_update_operator_role(
    user_id: int,
    body: AdminRoleUpdateRequest,
    request: Request,
    admin: User = Depends(require_permission("admins:write")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="Kullanici bulunamadi.")
    before = {"system_role": target.system_role}
    target.system_role = body.system_role.value
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_UPDATE_ROLE",
        resource_type="user",
        resource_id=str(target.id),
        before_value=before,
        after_value={"system_role": target.system_role},
        reason=body.reason,
        request=request,
    )
    await db.commit()
    return {"updated": True, "system_role": target.system_role}


@router.get("/settings")
async def admin_list_settings(
    _admin: User = Depends(require_permission("settings:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = list((await db.execute(select(SystemSetting).order_by(SystemSetting.key.asc()))).scalars().all())
    return {
        "settings": [
            {
                "key": s.key,
                "value_json": s.value_json,
                "description": s.description,
                "updated_at": s.updated_at.isoformat(),
            }
            for s in rows
        ]
    }


@router.put("/settings/{key}")
async def admin_update_setting(
    key: str,
    value_json: dict[str, Any],
    request: Request,
    admin: User = Depends(require_permission("settings:write")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    setting = (await db.execute(select(SystemSetting).where(SystemSetting.key == key))).scalar_one_or_none()
    if not setting:
        raise HTTPException(status_code=404, detail="Sistem ayari bulunamadi.")
    before = {"value_json": setting.value_json}
    setting.value_json = value_json
    setting.updated_by = admin.id
    await write_audit_log(
        db,
        admin_user_id=admin.id,
        action="ADMIN_UPDATE_SYSTEM_SETTING",
        resource_type="system_setting",
        resource_id=key,
        before_value=before,
        after_value={"value_json": value_json},
        request=request,
    )
    await db.commit()
    return {"updated": True}


@router.get("/audit-logs")
async def admin_list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_permission("audit:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = list(
        (
            await db.execute(
                select(AdminAuditLog, User)
                .join(User, User.id == AdminAuditLog.admin_user_id)
                .order_by(AdminAuditLog.created_at.desc())
                .limit(limit)
            )
        ).all()
    )
    return {
        "logs": [
            {
                "id": log.id,
                "admin_user_id": log.admin_user_id,
                "admin_name": usr.display_name,
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "before_value": log.before_value,
                "after_value": log.after_value,
                "reason": log.reason,
                "created_at": log.created_at.isoformat(),
            }
            for log, usr in rows
        ]
    }

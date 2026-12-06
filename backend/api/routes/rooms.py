from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.rbac import get_current_user
from backend.db import get_db
from backend.game.geo import point_in_area_geometry
from backend.models.area import GameArea
from backend.models.enums import AreaType, GameMode, GameStatus, PlayerRole, PlayerStatus, TeamType
from backend.models.game import GameEvent
from backend.models.game_config import GameConfig
from backend.models.room import Room, RoomPlayer
from backend.models.user import User
from backend.realtime.broadcaster import get_broadcaster
from backend.redis_store import get_ephemeral_store
from backend.schemas.common import (
    ReadyRequest,
    RoomCreateRequest,
    RoomJoinRequest,
    TeamSelectRequest,
)
from backend.services.room_service import (
    assign_marker_variant,
    build_room_snapshot,
    generate_invite_token,
    generate_room_code,
)

router = APIRouter(tags=["Rooms"])


@router.post("/api/rooms", status_code=status.HTTP_201_CREATED)
async def create_room(
    body: RoomCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    area_res = await db.execute(select(GameArea).where(GameArea.id == body.area_id))
    area = area_res.scalar_one_or_none()
    if not area or area.area_type != AreaType.PLAY_ZONE.value or not area.is_active:
        raise HTTPException(status_code=400, detail="Secili oyun alani aktif degil veya gecersiz.")

    if body.initial_lat is not None and body.initial_lng is not None:
        inside = point_in_area_geometry(
            body.initial_lat,
            body.initial_lng,
            area.geometry_type,
            area.geometry_json,
            area.center_lat,
            area.center_lng,
            area.radius_meters,
        )
        if not inside:
            raise HTTPException(status_code=400, detail="Oyun alani disinda oda olusturulamaz.")

    if body.config_id:
        cfg_res = await db.execute(select(GameConfig).where(GameConfig.id == body.config_id, GameConfig.is_active.is_(True)))
        cfg = cfg_res.scalar_one_or_none()
    else:
        cfg_res = await db.execute(select(GameConfig).where(GameConfig.is_default.is_(True), GameConfig.is_active.is_(True)).limit(1))
        cfg = cfg_res.scalar_one_or_none()

    if not cfg:
        raise HTTPException(status_code=400, detail="Gecerli oyun ayari profili bulunamadi.")

    mode = (body.game_mode.value if body.game_mode else cfg.settings_json.get("general", {}).get("default_mode", GameMode.SOLO.value))
    if mode not in (area.allowed_modes or []):
        raise HTTPException(status_code=400, detail="Secilen oyun modu bu alan icin izinli degil.")

    cfg_max = int(cfg.settings_json.get("general", {}).get("max_players", 20))
    max_players = min(body.max_players or cfg_max, area.max_players)

    code = generate_room_code()
    invite = generate_invite_token()
    now = datetime.now(timezone.utc)

    room = Room(
        code=code,
        title=body.title,
        owner_user_id=user.id,
        area_id=area.id,
        config_id=cfg.id,
        game_mode=mode,
        status=GameStatus.LOBBY.value,
        invite_token=invite,
        max_players=max_players,
        expires_at=now + timedelta(hours=6),
    )
    db.add(room)
    await db.flush()

    db.add(
        RoomPlayer(
            room_id=room.id,
            user_id=user.id,
            role=PlayerRole.HIDER.value,
            team=TeamType.NONE.value,
            player_status=PlayerStatus.READY.value,
            marker_variant=assign_marker_variant(set()),
            ready_at=now,
        )
    )
    db.add(
        GameEvent(
            event_id=str(uuid.uuid4()),
            room_id=room.id,
            event_type="room:created",
            actor_user_id=user.id,
            payload_json={"code": code, "area_id": area.id, "game_mode": mode},
        )
    )
    await db.commit()
    await db.refresh(room)

    store = get_ephemeral_store()
    return await build_room_snapshot(db, store, room, viewer_user_id=user.id)


async def _join_room_internal(
    db: AsyncSession,
    room: Room,
    user: User,
    invite_token: str | None = None,
) -> dict:
    if room.status in (GameStatus.FINISHED.value, GameStatus.CANCELLED.value, GameStatus.ABORTED.value):
        raise HTTPException(status_code=400, detail="Bu oda artik aktif degil.")

    # If invite_token provided, verify it matches
    if invite_token and invite_token != room.invite_token:
        raise HTTPException(status_code=403, detail="Gecersiz davet baglantisi.")

    players_res = await db.execute(select(RoomPlayer).where(RoomPlayer.room_id == room.id))
    all_players = list(players_res.scalars().all())
    active_players = [p for p in all_players if p.player_status not in (PlayerStatus.LEFT.value, PlayerStatus.KICKED.value)]

    existing = next((p for p in all_players if p.user_id == user.id), None)
    if existing:
        if existing.player_status == PlayerStatus.KICKED.value:
            raise HTTPException(status_code=403, detail="Bu odadan cikarildiniz.")
        if existing.player_status == PlayerStatus.LEFT.value:
            if room.status != GameStatus.LOBBY.value:
                raise HTTPException(status_code=400, detail="Oyun basladiktan sonra tekrar katilim kapali.")
            existing.player_status = PlayerStatus.WAITING.value
            existing.is_connected = True
            existing.last_seen_at = datetime.now(timezone.utc)
    else:
        if len(active_players) >= room.max_players:
            raise HTTPException(status_code=400, detail="Oda kapasitesi dolu.")

        used_variants = {p.marker_variant for p in all_players}
        role = PlayerRole.HIDER.value
        p_status = PlayerStatus.WAITING.value
        if room.status != GameStatus.LOBBY.value:
            # Late joiners become Spectators if game already started
            role = PlayerRole.SPECTATOR.value
            p_status = PlayerStatus.SPECTATING.value

        db.add(
            RoomPlayer(
                room_id=room.id,
                user_id=user.id,
                role=role,
                team=TeamType.NONE.value,
                player_status=p_status,
                marker_variant=assign_marker_variant(used_variants),
            )
        )
        db.add(
            GameEvent(
                event_id=str(uuid.uuid4()),
                room_id=room.id,
                event_type="player:joined",
                actor_user_id=user.id,
                payload_json={"display_name": user.display_name},
            )
        )

    await db.commit()
    broadcaster = get_broadcaster()
    await broadcaster.broadcast_room_event(
        room.id,
        "player:joined",
        {"user_id": user.id, "display_name": user.display_name},
    )
    store = get_ephemeral_store()
    return await build_room_snapshot(db, store, room, viewer_user_id=user.id)


@router.post("/api/rooms/{room_id}/join")
async def join_room_by_id(
    room_id: str,
    body: RoomJoinRequest | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(select(Room).where(Room.id == room_id))
    room = res.scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Oda bulunamadi.")
    return await _join_room_internal(db, room, user, invite_token=body.invite_token if body else None)


@router.post("/api/rooms/code/{code}/join")
async def join_room_by_code(
    code: str,
    body: RoomJoinRequest | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(select(Room).where(Room.code == code.strip().upper()))
    room = res.scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Oda kodu bulunamadi.")
    return await _join_room_internal(db, room, user, invite_token=body.invite_token if body else None)


@router.get("/api/rooms/{room_id}")
async def get_room_snapshot(
    room_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(select(Room).where(Room.id == room_id))
    room = res.scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Oda bulunamadi.")

    rp_res = await db.execute(
        select(RoomPlayer).where(
            RoomPlayer.room_id == room.id,
            RoomPlayer.user_id == user.id,
            RoomPlayer.player_status.notin_([PlayerStatus.LEFT.value, PlayerStatus.KICKED.value]),
        )
    )
    if not rp_res.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Bu odayi goruntulemek icin odaya katilmalisiniz.")

    store = get_ephemeral_store()
    return await build_room_snapshot(db, store, room, viewer_user_id=user.id)


@router.post("/api/rooms/{room_id}/ready")
async def toggle_ready(
    room_id: str,
    body: ReadyRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(select(Room).where(Room.id == room_id))
    room = res.scalar_one_or_none()
    if not room or room.status != GameStatus.LOBBY.value:
        raise HTTPException(status_code=400, detail="Hazir durumu yalnizca lobide degistirilebilir.")

    rp_res = await db.execute(select(RoomPlayer).where(RoomPlayer.room_id == room_id, RoomPlayer.user_id == user.id))
    rp = rp_res.scalar_one_or_none()
    if not rp or rp.player_status in (PlayerStatus.LEFT.value, PlayerStatus.KICKED.value):
        raise HTTPException(status_code=403, detail="Oda uyesi degilsiniz.")

    rp.player_status = PlayerStatus.READY.value if body.ready else PlayerStatus.WAITING.value
    rp.ready_at = datetime.now(timezone.utc) if body.ready else None
    await db.commit()

    await get_broadcaster().broadcast_room_event(
        room_id,
        "player:ready_changed",
        {"user_id": user.id, "player_status": rp.player_status},
    )
    return {"user_id": user.id, "player_status": rp.player_status}


@router.post("/api/rooms/{room_id}/team")
async def select_team(
    room_id: str,
    body: TeamSelectRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(select(Room).where(Room.id == room_id))
    room = res.scalar_one_or_none()
    if not room or room.status != GameStatus.LOBBY.value:
        raise HTTPException(status_code=400, detail="Takim secimi yalnizca lobi asamasinda yapilabilir.")

    rp_res = await db.execute(select(RoomPlayer).where(RoomPlayer.room_id == room_id, RoomPlayer.user_id == user.id))
    rp = rp_res.scalar_one_or_none()
    if not rp:
        raise HTTPException(status_code=403, detail="Oda uyesi degilsiniz.")

    rp.team = body.team.value
    await db.commit()
    await get_broadcaster().broadcast_room_event(
        room_id,
        "player:team_changed",
        {"user_id": user.id, "team": rp.team},
    )
    return {"user_id": user.id, "team": rp.team}


@router.post("/api/rooms/{room_id}/leave")
async def leave_room(
    room_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rp_res = await db.execute(select(RoomPlayer).where(RoomPlayer.room_id == room_id, RoomPlayer.user_id == user.id))
    rp = rp_res.scalar_one_or_none()
    if not rp:
        raise HTTPException(status_code=404, detail="Oda uyeligi bulunamadi.")

    rp.player_status = PlayerStatus.LEFT.value
    rp.is_connected = False
    await get_ephemeral_store().delete_location(room_id, user.id)
    await db.commit()

    await get_broadcaster().broadcast_room_event(
        room_id,
        "player:left",
        {"user_id": user.id},
    )
    return {"left": True}

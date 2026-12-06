from __future__ import annotations

import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.game.checkpoints import compute_active_checkpoints
from backend.game.geo import approximate_circle_for_ping
from backend.game.safe_zone import compute_safe_zone_state
from backend.game.visibility import can_viewer_see_target_location
from backend.models.area import GameArea
from backend.models.enums import AreaType, GameStatus, PlayerStatus
from backend.models.game import Game, GameEvent
from backend.models.room import Room, RoomPlayer
from backend.models.user import User
from backend.redis_store import EphemeralService

CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"

MARKER_SHAPES = [
    "hexagon",
    "diamond",
    "shield",
    "beacon",
    "triangle",
    "octagon",
    "compass",
    "star4",
    "chevron",
    "pulse",
]


def generate_room_code(length: int = 8) -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def generate_invite_token() -> str:
    return secrets.token_urlsafe(24)


def assign_marker_variant(existing_variants: set[str]) -> str:
    for idx in range(1, 100):
        shape = MARKER_SHAPES[(idx - 1) % len(MARKER_SHAPES)]
        candidate = f"{shape}-{idx:02d}"
        if candidate not in existing_variants:
            return candidate
    return f"hexagon-{secrets.randbelow(900) + 100}"


async def build_room_snapshot(
    db: AsyncSession,
    store: EphemeralService,
    room: Room,
    viewer_user_id: int,
    is_admin: bool = False,
    admin_exact: bool = False,
) -> dict[str, Any]:
    area_res = await db.execute(select(GameArea).where(GameArea.id == room.area_id))
    area = area_res.scalar_one_or_none()

    sub_areas_res = await db.execute(
        select(GameArea).where(GameArea.parent_area_id == room.area_id, GameArea.is_active.is_(True))
    )
    sub_areas = list(sub_areas_res.scalars().all())

    players_res = await db.execute(
        select(RoomPlayer, User)
        .join(User, User.id == RoomPlayer.user_id)
        .where(
            RoomPlayer.room_id == room.id,
            RoomPlayer.player_status.notin_([PlayerStatus.LEFT.value, PlayerStatus.KICKED.value]),
        )
        .order_by(RoomPlayer.joined_at.asc())
    )
    player_rows = list(players_res.all())
    players_by_id = {rp.user_id: rp for rp, _ in player_rows}
    viewer_player = players_by_id.get(viewer_user_id)

    game_res = await db.execute(
        select(Game).where(Game.room_id == room.id).order_by(Game.started_at.desc()).limit(1)
    )
    game = game_res.scalar_one_or_none()

    # Load config snapshot or fallback to room config
    config_snapshot: dict[str, Any] = {}
    if game:
        config_snapshot = game.config_snapshot
    else:
        from backend.models.game_config import GameConfig

        cfg_res = await db.execute(select(GameConfig).where(GameConfig.id == room.config_id))
        cfg = cfg_res.scalar_one_or_none()
        if cfg:
            config_snapshot = cfg.settings_json

    now = datetime.now(timezone.utc)
    safe_zone_data = None
    active_checkpoints: list[dict[str, Any]] = []
    if game and area and game.status in (GameStatus.HIDING.value, GameStatus.ACTIVE.value, GameStatus.PAUSED.value):
        sz = compute_safe_zone_state(
            area.center_lat,
            area.center_lng,
            game.started_at,
            game.total_paused_seconds,
            config_snapshot,
            now=now,
        )
        safe_zone_data = {
            "enabled": sz.enabled,
            "is_shrinking_active": sz.is_shrinking_active,
            "center_lat": sz.center_lat,
            "center_lng": sz.center_lng,
            "current_radius_meters": sz.current_radius_meters,
            "next_radius_meters": sz.next_radius_meters,
            "final_radius_meters": sz.final_radius_meters,
            "next_shrink_at": sz.next_shrink_at,
        }
        child_cps = [sa for sa in sub_areas if sa.area_type == AreaType.CHECKPOINT.value]
        active_checkpoints = compute_active_checkpoints(
            child_cps,
            game.started_at,
            game.total_paused_seconds,
            config_snapshot,
            now=now,
        )

    # Visibility-filtered live locations
    raw_locations = await store.get_room_locations(room.id)
    visible_locations: list[dict[str, Any]] = []
    for target_uid, loc in raw_locations.items():
        target_rp = players_by_id.get(target_uid)
        if not target_rp:
            continue
        if is_admin:
            if admin_exact:
                visible_locations.append(
                    {
                        "user_id": target_uid,
                        "lat": loc.lat,
                        "lng": loc.lng,
                        "accuracy": loc.accuracy,
                        "heading": loc.heading,
                        "speed": loc.speed,
                        "received_at": loc.received_at,
                        "approximate": False,
                    }
                )
            else:
                alat, alng = approximate_circle_for_ping(loc.lat, loc.lng, 75.0)
                visible_locations.append(
                    {
                        "user_id": target_uid,
                        "lat": alat,
                        "lng": alng,
                        "accuracy": 75.0,
                        "heading": None,
                        "speed": None,
                        "received_at": loc.received_at,
                        "approximate": True,
                    }
                )
            continue

        if not viewer_player:
            continue

        allowed, approx_only = can_viewer_see_target_location(
            viewer_user_id=viewer_player.user_id,
            viewer_role=viewer_player.role,
            viewer_team=viewer_player.team,
            target_user_id=target_rp.user_id,
            target_role=target_rp.role,
            target_team=target_rp.team,
            target_status=target_rp.player_status,
            game_status=game.status if game else room.status,
            config_snapshot=config_snapshot,
        )
        if not allowed:
            continue

        if approx_only:
            alat, alng = approximate_circle_for_ping(loc.lat, loc.lng, 80.0)
            visible_locations.append(
                {
                    "user_id": target_uid,
                    "lat": alat,
                    "lng": alng,
                    "accuracy": 80.0,
                    "heading": None,
                    "speed": None,
                    "received_at": loc.received_at,
                    "approximate": True,
                }
            )
        else:
            visible_locations.append(
                {
                    "user_id": target_uid,
                    "lat": loc.lat,
                    "lng": loc.lng,
                    "accuracy": loc.accuracy,
                    "heading": loc.heading,
                    "speed": loc.speed,
                    "received_at": loc.received_at,
                    "approximate": False,
                }
            )

    pings = await store.get_active_pings(room.id)

    events_res = await db.execute(
        select(GameEvent)
        .where(GameEvent.room_id == room.id)
        .order_by(GameEvent.created_at.desc())
        .limit(40)
    )
    events = [
        {
            "event_id": ev.event_id,
            "event_type": ev.event_type,
            "actor_user_id": ev.actor_user_id,
            "target_user_id": ev.target_user_id,
            "payload": ev.payload_json,
            "created_at": ev.created_at.isoformat(),
        }
        for ev in reversed(list(events_res.scalars().all()))
    ]

    return {
        "room": {
            "id": room.id,
            "code": room.code,
            "title": room.title,
            "owner_user_id": room.owner_user_id,
            "area_id": room.area_id,
            "config_id": room.config_id,
            "game_mode": room.game_mode,
            "status": room.status,
            "invite_token": room.invite_token,
            "max_players": room.max_players,
            "created_at": room.created_at.isoformat(),
            "expires_at": room.expires_at.isoformat(),
        },
        "area": {
            "id": area.id,
            "name": area.name,
            "description": area.description,
            "area_type": area.area_type,
            "geometry_type": area.geometry_type,
            "geometry_json": area.geometry_json,
            "center_lat": area.center_lat,
            "center_lng": area.center_lng,
            "radius_meters": area.radius_meters,
            "no_go_zones": [
                {
                    "id": sa.id,
                    "name": sa.name,
                    "geometry_type": sa.geometry_type,
                    "geometry_json": sa.geometry_json,
                    "center_lat": sa.center_lat,
                    "center_lng": sa.center_lng,
                    "radius_meters": sa.radius_meters,
                }
                for sa in sub_areas
                if sa.area_type == AreaType.NO_GO_ZONE.value
            ],
            "spawn_points": [
                {
                    "id": sa.id,
                    "name": sa.name,
                    "center_lat": sa.center_lat,
                    "center_lng": sa.center_lng,
                }
                for sa in sub_areas
                if sa.area_type == AreaType.SPAWN_POINT.value
            ],
        }
        if area
        else None,
        "game": {
            "id": game.id,
            "status": game.status,
            "game_mode": game.game_mode,
            "config_version": game.config_version,
            "config_snapshot": config_snapshot,
            "phase_started_at": game.phase_started_at.isoformat(),
            "phase_ends_at": game.phase_ends_at.isoformat() if game.phase_ends_at else None,
            "started_at": game.started_at.isoformat(),
            "finished_at": game.finished_at.isoformat() if game.finished_at else None,
            "winner_team": game.winner_team,
            "winner_user_id": game.winner_user_id,
            "finish_reason": game.finish_reason,
            "safe_zone": safe_zone_data,
            "active_checkpoints": active_checkpoints,
        }
        if game
        else {
            "id": None,
            "status": room.status,
            "game_mode": room.game_mode,
            "config_snapshot": config_snapshot,
            "safe_zone": None,
            "active_checkpoints": [],
        },
        "players": [
            {
                "user_id": rp.user_id,
                "display_name": usr.display_name,
                "username": usr.username,
                "role": rp.role,
                "team": rp.team,
                "player_status": rp.player_status,
                "marker_variant": rp.marker_variant,
                "is_connected": rp.is_connected,
                "joined_at": rp.joined_at.isoformat(),
                "ready_at": rp.ready_at.isoformat() if rp.ready_at else None,
                "caught_at": rp.caught_at.isoformat() if rp.caught_at else None,
                "catches_count": rp.catches_count,
                "checkpoints_reached": rp.checkpoints_reached,
                "last_seen_at": rp.last_seen_at.isoformat(),
            }
            for rp, usr in player_rows
        ],
        "locations": visible_locations,
        "pings": pings,
        "events": events,
    }

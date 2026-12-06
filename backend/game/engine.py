from __future__ import annotations

import math
import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.game.checkpoints import compute_active_checkpoints
from backend.game.geo import haversine_meters, point_in_area_geometry
from backend.game.safe_zone import compute_safe_zone_state, is_inside_safe_zone
from backend.game.state_machine import assert_transition
from backend.models.area import GameArea
from backend.models.enums import (
    AreaType,
    GameMode,
    GameStatus,
    PlayerRole,
    PlayerStatus,
    TeamType,
)
from backend.models.game import Game, GameEvent, PlayerLocation
from backend.models.game_config import GameConfig
from backend.models.room import Room, RoomPlayer
from backend.models.user import User
from backend.redis_store import EphemeralLocation, EphemeralService


def assign_roles_and_teams(
    players: list[RoomPlayer],
    config_snapshot: dict[str, Any],
    game_mode: str,
    explicit_seekers: list[int] | None = None,
) -> None:
    """Assign SEEKER/HIDER roles and teams fairly on the server."""
    general = config_snapshot.get("general", {})
    total = len(players)
    if total == 0:
        return

    ratio_per = int(general.get("seeker_ratio_per_players", 0))
    if game_mode == GameMode.TEAM.value:
        ratio = float(general.get("team_hunter_ratio", 0.25))
        target_seekers = max(1, min(total - 1, round(total * ratio)))
    elif ratio_per > 0:
        target_seekers = max(1, min(total - 1, math.ceil(total / ratio_per)))
    else:
        target_seekers = max(1, min(total - 1, int(general.get("seeker_count", 1))))

    seeker_ids: set[int] = set()
    if explicit_seekers:
        valid_ids = {p.user_id for p in players}
        for uid in explicit_seekers:
            if uid in valid_ids and len(seeker_ids) < target_seekers:
                seeker_ids.add(uid)

    if game_mode == GameMode.TEAM.value and not bool(general.get("auto_team_assign", True)):
        # Respect player's manual HUNTER choice first
        for p in players:
            if p.team == TeamType.HUNTERS.value and len(seeker_ids) < max(1, total - 1):
                seeker_ids.add(p.user_id)

    remaining = [p.user_id for p in players if p.user_id not in seeker_ids]
    random.shuffle(remaining)
    while len(seeker_ids) < target_seekers and remaining:
        seeker_ids.add(remaining.pop())

    for p in players:
        p.player_status = PlayerStatus.ACTIVE.value
        p.caught_at = None
        p.caught_by = None
        if p.user_id in seeker_ids:
            p.role = PlayerRole.SEEKER.value
            p.team = TeamType.HUNTERS.value if game_mode in (GameMode.TEAM.value, GameMode.INFECTION.value) else TeamType.NONE.value
        else:
            p.role = PlayerRole.HIDER.value
            p.team = TeamType.HIDERS.value if game_mode in (GameMode.TEAM.value, GameMode.INFECTION.value) else TeamType.NONE.value


def evaluate_location_anti_cheat(
    prev_loc: EphemeralLocation | None,
    new_lat: float,
    new_lng: float,
    accuracy: float,
    client_timestamp_ms: int | None,
    server_now_ts: float,
) -> tuple[bool, float, list[str]]:
    """
    Evaluate incoming GPS update for anti-cheat signals.
    Returns (accepted_for_play, risk_delta, flag_names).
    Note: Does NOT auto-ban; raises risk score for moderator review.
    """
    flags: list[str] = []
    risk_delta = 0.0

    if client_timestamp_ms is not None:
        client_sec = client_timestamp_ms / 1000.0
        drift = abs(server_now_ts - client_sec)
        if drift > 120.0:
            flags.append("TIMESTAMP_DRIFT")
            risk_delta += 1.0

    if accuracy > 250.0:
        flags.append("EXTREME_LOW_ACCURACY")
        risk_delta += 0.5

    if prev_loc is not None:
        dt = max(0.5, server_now_ts - prev_loc.received_at)
        dist = haversine_meters(prev_loc.lat, prev_loc.lng, new_lat, new_lng)
        speed_mps = dist / dt
        # > 40 m/s (144 km/h) in a short interval is physically implausible for foot play
        if dist > 80.0 and speed_mps > 40.0:
            flags.append("IMPOSSIBLE_SPEED_JUMP")
            risk_delta += 3.0
            # Reject extreme teleportation from updating live state while flagging
            return False, risk_delta, flags

    return True, risk_delta, flags


async def start_game_for_room(
    db: AsyncSession,
    room: Room,
    actor_user_id: int,
    require_all_ready: bool = False,
    explicit_seekers: list[int] | None = None,
) -> Game:
    if room.status != GameStatus.LOBBY.value:
        raise ValueError("Oda yalnizca lobi durumundayken baslatilabilir.")

    area_res = await db.execute(select(GameArea).where(GameArea.id == room.area_id))
    area = area_res.scalar_one_or_none()
    if not area or not area.is_active:
        raise ValueError("Secili oyun alani aktif degil.")

    cfg_res = await db.execute(select(GameConfig).where(GameConfig.id == room.config_id))
    cfg = cfg_res.scalar_one_or_none()
    if not cfg:
        raise ValueError("Oyun ayari profili bulunamadi.")

    players_res = await db.execute(
        select(RoomPlayer).where(
            RoomPlayer.room_id == room.id,
            RoomPlayer.player_status.notin_([PlayerStatus.LEFT.value, PlayerStatus.KICKED.value]),
        )
    )
    players = list(players_res.scalars().all())

    snapshot = dict(cfg.settings_json)
    min_players = max(int(snapshot.get("general", {}).get("min_players", 2)), area.min_players)
    if len(players) < min_players:
        raise ValueError(f"Oyunu baslatmak icin en az {min_players} oyuncu gereklidir.")

    if require_all_ready:
        not_ready = [p for p in players if p.user_id != room.owner_user_id and p.player_status != PlayerStatus.READY.value]
        if not_ready:
            raise ValueError("Tum oyuncular hazir olmadan oyun baslatilamaz.")

    assign_roles_and_teams(players, snapshot, room.game_mode, explicit_seekers=explicit_seekers)

    now = datetime.now(timezone.utc)
    countdown_sec = int(snapshot.get("general", {}).get("countdown_seconds", 10))
    assert_transition(room.status, GameStatus.COUNTDOWN)

    game = Game(
        room_id=room.id,
        config_id=cfg.id,
        config_snapshot=snapshot,
        config_version=cfg.version,
        game_mode=room.game_mode,
        status=GameStatus.COUNTDOWN.value,
        phase_started_at=now,
        phase_ends_at=now + timedelta(seconds=countdown_sec),
        started_at=now,
        runtime_state_json={
            "area_center_lat": area.center_lat,
            "area_center_lng": area.center_lng,
            "oob_since": {},
            "checkpoint_claims": {},
        },
    )
    room.status = GameStatus.COUNTDOWN.value
    db.add(game)
    await db.flush()

    db.add(
        GameEvent(
            event_id=str(uuid.uuid4()),
            room_id=room.id,
            game_id=game.id,
            event_type="game:countdown",
            actor_user_id=actor_user_id,
            payload_json={
                "countdown_seconds": countdown_sec,
                "phase_ends_at": game.phase_ends_at.isoformat() if game.phase_ends_at else None,
            },
        )
    )
    await db.commit()
    await db.refresh(game)
    return game


async def tick_active_games(
    db: AsyncSession,
    store: EphemeralService,
    broadcaster: Any,
) -> None:
    """Advance game state machine timers, safe zone shrinks, checkpoints, and TTL cleanup."""
    now = datetime.now(timezone.utc)

    # Purge expired fallback PlayerLocation rows
    await db.execute(delete(PlayerLocation).where(PlayerLocation.expires_at < now))

    games_res = await db.execute(
        select(Game).where(
            Game.status.in_([
                GameStatus.COUNTDOWN.value,
                GameStatus.HIDING.value,
                GameStatus.ACTIVE.value,
            ])
        )
    )
    active_games = list(games_res.scalars().all())
    if not active_games:
        await db.commit()
        return

    for game in active_games:
        room_res = await db.execute(select(Room).where(Room.id == game.room_id))
        room = room_res.scalar_one_or_none()
        if not room:
            continue

        area_res = await db.execute(select(GameArea).where(GameArea.id == room.area_id))
        area = area_res.scalar_one_or_none()
        if not area:
            continue

        general = game.config_snapshot.get("general", {})
        end_cfg = game.config_snapshot.get("end_conditions", {})
        phase_ends = game.phase_ends_at
        if phase_ends and phase_ends.tzinfo is None:
            phase_ends = phase_ends.replace(tzinfo=timezone.utc)

        # 1. COUNTDOWN -> HIDING (or ACTIVE if hiding_duration_seconds == 0)
        if game.status == GameStatus.COUNTDOWN.value and phase_ends and now >= phase_ends:
            hiding_sec = int(general.get("hiding_duration_seconds", 45))
            if hiding_sec > 0:
                assert_transition(game.status, GameStatus.HIDING)
                game.status = GameStatus.HIDING.value
                game.phase_started_at = now
                game.phase_ends_at = now + timedelta(seconds=hiding_sec)
                room.status = GameStatus.HIDING.value
                ev_type = "game:hiding_started"
            else:
                duration_min = int(general.get("game_duration_minutes", 20))
                assert_transition(game.status, GameStatus.ACTIVE)
                game.status = GameStatus.ACTIVE.value
                game.phase_started_at = now
                game.phase_ends_at = now + timedelta(minutes=duration_min)
                room.status = GameStatus.ACTIVE.value
                ev_type = "game:started"

            ev_id = str(uuid.uuid4())
            db.add(
                GameEvent(
                    event_id=ev_id,
                    room_id=room.id,
                    game_id=game.id,
                    event_type=ev_type,
                    payload_json={"phase_ends_at": game.phase_ends_at.isoformat()},
                )
            )
            await broadcaster.broadcast_room_event(
                room.id,
                ev_type,
                {
                    "game_id": game.id,
                    "status": game.status,
                    "phase_ends_at": game.phase_ends_at.isoformat(),
                },
                event_id=ev_id,
            )

        # 2. HIDING -> ACTIVE
        elif game.status == GameStatus.HIDING.value and phase_ends and now >= phase_ends:
            duration_min = int(general.get("game_duration_minutes", 20))
            assert_transition(game.status, GameStatus.ACTIVE)
            game.status = GameStatus.ACTIVE.value
            game.phase_started_at = now
            game.phase_ends_at = now + timedelta(minutes=duration_min)
            room.status = GameStatus.ACTIVE.value
            ev_id = str(uuid.uuid4())
            db.add(
                GameEvent(
                    event_id=ev_id,
                    room_id=room.id,
                    game_id=game.id,
                    event_type="game:started",
                    payload_json={"phase_ends_at": game.phase_ends_at.isoformat()},
                )
            )
            await broadcaster.broadcast_room_event(
                room.id,
                "game:started",
                {
                    "game_id": game.id,
                    "status": game.status,
                    "phase_ends_at": game.phase_ends_at.isoformat(),
                },
                event_id=ev_id,
            )

        # 3. ACTIVE: time expiry, Safe Zone checks, and Checkpoints
        elif game.status == GameStatus.ACTIVE.value:
            if phase_ends and now >= phase_ends and end_cfg.get("end_on_time_expire", True):
                assert_transition(game.status, GameStatus.FINISHED)
                game.status = GameStatus.FINISHED.value
                game.finished_at = now
                game.winner_team = TeamType.HIDERS.value
                game.finish_reason = "TIME_EXPIRED"
                room.status = GameStatus.FINISHED.value
                ev_id = str(uuid.uuid4())
                db.add(
                    GameEvent(
                        event_id=ev_id,
                        room_id=room.id,
                        game_id=game.id,
                        event_type="game:finished",
                        payload_json={"winner_team": TeamType.HIDERS.value, "finish_reason": "TIME_EXPIRED"},
                    )
                )
                await broadcaster.broadcast_room_event(
                    room.id,
                    "game:finished",
                    {"winner_team": TeamType.HIDERS.value, "finish_reason": "TIME_EXPIRED"},
                    event_id=ev_id,
                )
                if game.config_snapshot.get("location", {}).get("delete_locations_after_game", True):
                    await store.clear_room_locations(room.id)
                continue

            # Safe zone & checkpoint evaluation
            sz_state = compute_safe_zone_state(
                area.center_lat,
                area.center_lng,
                game.started_at,
                game.total_paused_seconds,
                game.config_snapshot,
                now=now,
            )
            runtime = dict(game.runtime_state_json or {})
            prev_step = runtime.get("sz_step_index", -1)
            if sz_state.enabled and sz_state.step_index != prev_step:
                runtime["sz_step_index"] = sz_state.step_index
                await broadcaster.broadcast_room_event(
                    room.id,
                    "game:safe_zone_updated",
                    {
                        "enabled": sz_state.enabled,
                        "is_shrinking_active": sz_state.is_shrinking_active,
                        "center_lat": sz_state.center_lat,
                        "center_lng": sz_state.center_lng,
                        "current_radius_meters": sz_state.current_radius_meters,
                        "next_radius_meters": sz_state.next_radius_meters,
                        "next_shrink_at": sz_state.next_shrink_at,
                    },
                )

            # Checkpoints broadcast when cycle changes
            cp_res = await db.execute(
                select(GameArea).where(
                    GameArea.parent_area_id == area.id,
                    GameArea.area_type == AreaType.CHECKPOINT.value,
                    GameArea.is_active.is_(True),
                )
            )
            child_cps = list(cp_res.scalars().all())
            active_cps = compute_active_checkpoints(
                child_cps,
                game.started_at,
                game.total_paused_seconds,
                game.config_snapshot,
                now=now,
            )
            cp_signature = [c["id"] for c in active_cps]
            if cp_signature != runtime.get("active_cp_ids"):
                runtime["active_cp_ids"] = cp_signature
                await broadcaster.broadcast_room_event(
                    room.id,
                    "game:checkpoint_updated",
                    {"checkpoints": active_cps},
                )

            # Out-of-bounds checks for active hiders
            if sz_state.enabled:
                sz_cfg = game.config_snapshot.get("safe_zone", {})
                tolerance = float(sz_cfg.get("out_of_bounds_tolerance_seconds", 20))
                penalty = sz_cfg.get("out_of_bounds_penalty", "ELIMINATE")
                oob_since: dict[str, float] = dict(runtime.get("oob_since", {}))
                locs = await store.get_room_locations(room.id)
                players_res = await db.execute(select(RoomPlayer).where(RoomPlayer.room_id == room.id))
                players = list(players_res.scalars().all())

                no_go_res = await db.execute(
                    select(GameArea).where(
                        GameArea.parent_area_id == area.id,
                        GameArea.area_type == AreaType.NO_GO_ZONE.value,
                        GameArea.is_active.is_(True),
                    )
                )
                no_go_zones = list(no_go_res.scalars().all())

                for p in players:
                    if p.player_status != PlayerStatus.ACTIVE.value or p.role != PlayerRole.HIDER.value:
                        oob_since.pop(str(p.user_id), None)
                        continue
                    loc = locs.get(p.user_id)
                    if not loc:
                        continue
                    inside_sz = is_inside_safe_zone(loc.lat, loc.lng, sz_state)
                    in_nogo = any(
                        point_in_area_geometry(
                            loc.lat, loc.lng, ng.geometry_type, ng.geometry_json, ng.center_lat, ng.center_lng, ng.radius_meters
                        )
                        for ng in no_go_zones
                    )
                    if not inside_sz or in_nogo:
                        uid_key = str(p.user_id)
                        if uid_key not in oob_since:
                            oob_since[uid_key] = now.timestamp()
                            await broadcaster.send_to_user(
                                room.id,
                                p.user_id,
                                "system:warning",
                                {
                                    "code": "OUT_OF_SAFE_ZONE",
                                    "message": "Guvenli bolge disindasiniz. Lutfen alana geri donun.",
                                    "tolerance_seconds": tolerance,
                                },
                            )
                        elif (now.timestamp() - oob_since[uid_key]) >= tolerance and penalty == "ELIMINATE":
                            p.player_status = PlayerStatus.ELIMINATED.value
                            if game.config_snapshot.get("general", {}).get("spectator_mode_enabled", True):
                                p.role = PlayerRole.SPECTATOR.value
                                p.team = TeamType.NONE.value
                            await store.delete_location(room.id, p.user_id)
                            oob_since.pop(uid_key, None)
                            ev_id = str(uuid.uuid4())
                            db.add(
                                GameEvent(
                                    event_id=ev_id,
                                    room_id=room.id,
                                    game_id=game.id,
                                    event_type="player:eliminated_oob",
                                    target_user_id=p.user_id,
                                    payload_json={"reason": "SAFE_ZONE_TIMEOUT"},
                                )
                            )
                            await broadcaster.broadcast_room_event(
                                room.id,
                                "player:role_changed",
                                {
                                    "user_id": p.user_id,
                                    "role": p.role,
                                    "player_status": p.player_status,
                                    "reason": "SAFE_ZONE_TIMEOUT",
                                },
                                event_id=ev_id,
                            )
                    else:
                        oob_since.pop(str(p.user_id), None)

                runtime["oob_since"] = oob_since
            game.runtime_state_json = runtime

    await db.commit()

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from backend.auth.rbac import has_permission, write_audit_log
from backend.auth.tokens import TokenError, decode_access_token
from backend.config import get_settings
from backend.db import get_session_factory
from backend.game.capture import CaptureError, execute_capture
from backend.game.checkpoints import compute_active_checkpoints, find_reached_checkpoint
from backend.game.engine import evaluate_location_anti_cheat
from backend.game.geo import approximate_circle_for_ping, validate_lat_lng
from backend.game.state_machine import assert_transition
from backend.models.area import GameArea
from backend.models.enums import ADMIN_ROLES, AreaType, GameStatus, PlayerRole, PlayerStatus, TeamType
from backend.models.game import Game, GameEvent, PlayerLocation
from backend.models.room import Room, RoomPlayer
from backend.models.user import User
from backend.realtime.broadcaster import ActiveSocket, get_broadcaster
from backend.realtime.events import build_event_envelope
from backend.redis_store import EphemeralLocation, get_ephemeral_store
from backend.services.room_service import build_room_snapshot

router = APIRouter()


@router.websocket("/ws/rooms/{room_id}")
async def room_websocket(
    websocket: WebSocket,
    room_id: str,
    token: str = Query(...),
    admin_exact: bool = Query(default=False),
) -> None:
    settings = get_settings()
    store = get_ephemeral_store()
    broadcaster = get_broadcaster()

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
        token_scope = payload.get("scope", "player")
    except (TokenError, ValueError):
        await websocket.close(code=4401, reason="Invalid token")
        return

    is_admin_observer = False
    admin_exact_allowed = False

    session_factory = get_session_factory()
    async with session_factory() as db:
        user_res = await db.execute(select(User).where(User.id == user_id))
        user = user_res.scalar_one_or_none()
        if not user:
            await websocket.close(code=4401, reason="User not found")
            return

        room_res = await db.execute(select(Room).where(Room.id == room_id))
        room = room_res.scalar_one_or_none()
        if not room:
            await websocket.close(code=4404, reason="Room not found")
            return

        if token_scope == "admin" and user.system_role in {r.value for r in ADMIN_ROLES}:
            if not has_permission(user.system_role, "games:read"):
                await websocket.close(code=4403, reason="Forbidden")
                return
            is_admin_observer = True
            if admin_exact and has_permission(user.system_role, "games:view_exact_coords"):
                admin_exact_allowed = True
                await write_audit_log(
                    db,
                    admin_user_id=user.id,
                    action="VIEW_LIVE_EXACT_COORDINATES",
                    resource_type="room",
                    resource_id=room.id,
                    reason="Canli oyun haritasinda tam koordinat goruntuleme",
                )
                await db.commit()
        else:
            rp_res = await db.execute(
                select(RoomPlayer).where(
                    RoomPlayer.room_id == room_id,
                    RoomPlayer.user_id == user_id,
                    RoomPlayer.player_status.notin_([PlayerStatus.LEFT.value, PlayerStatus.KICKED.value]),
                )
            )
            rp = rp_res.scalar_one_or_none()
            if not rp:
                await websocket.close(code=4403, reason="Not a member of room")
                return
            rp.is_connected = True
            rp.last_seen_at = datetime.now(timezone.utc)
            await db.commit()

        if broadcaster.user_connection_count(user_id) >= 5:
            await websocket.close(code=4429, reason="Too many active connections")
            return

        await websocket.accept()
        conn = ActiveSocket(
            websocket=websocket,
            user_id=user_id,
            room_id=room_id,
            is_admin_observer=is_admin_observer,
            admin_exact_allowed=admin_exact_allowed,
        )
        await broadcaster.register(conn)

        snapshot = await build_room_snapshot(
            db,
            store,
            room,
            viewer_user_id=user_id,
            is_admin=is_admin_observer,
            admin_exact=admin_exact_allowed,
        )
        await websocket.send_json(build_event_envelope("room:state", room_id, snapshot))

    try:
        while True:
            raw_msg = await websocket.receive_json()
            if not isinstance(raw_msg, dict):
                continue

            msg_type = str(raw_msg.get("type", ""))
            if msg_type == "ping":
                await websocket.send_json({"type": "pong", "server_timestamp": int(datetime.now(timezone.utc).timestamp() * 1000)})
                continue

            if is_admin_observer:
                await websocket.send_json(
                    build_event_envelope("system:error", room_id, {"code": "READ_ONLY", "message": "Izleme baglantisi salt okunurdur."})
                )
                continue

            session_factory = get_session_factory()
            async with session_factory() as db:
                await _handle_client_message(
                    db=db,
                    store=store,
                    broadcaster=broadcaster,
                    websocket=websocket,
                    room_id=room_id,
                    user_id=user_id,
                    msg_type=msg_type,
                    raw_msg=raw_msg,
                    is_mock_allowed=settings.is_mock_gps_allowed,
                    default_ttl=settings.location_ttl_seconds,
                )
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        await broadcaster.unregister(conn)
        if not is_admin_observer:
            session_factory = get_session_factory()
            async with session_factory() as db:
                rp_res = await db.execute(
                    select(RoomPlayer).where(RoomPlayer.room_id == room_id, RoomPlayer.user_id == user_id)
                )
                rp = rp_res.scalar_one_or_none()
                if rp:
                    rp.is_connected = False
                    rp.last_seen_at = datetime.now(timezone.utc)
                    await db.commit()


async def _handle_client_message(
    db: Any,
    store: Any,
    broadcaster: Any,
    websocket: WebSocket,
    room_id: str,
    user_id: int,
    msg_type: str,
    raw_msg: dict[str, Any],
    is_mock_allowed: bool,
    default_ttl: int,
) -> None:
    room_res = await db.execute(select(Room).where(Room.id == room_id))
    room = room_res.scalar_one_or_none()
    if not room:
        return

    players_res = await db.execute(
        select(RoomPlayer).where(
            RoomPlayer.room_id == room_id,
            RoomPlayer.player_status.notin_([PlayerStatus.LEFT.value, PlayerStatus.KICKED.value]),
        )
    )
    players = list(players_res.scalars().all())
    players_by_id = {p.user_id: p for p in players}
    actor = players_by_id.get(user_id)
    if not actor:
        return

    game_res = await db.execute(
        select(Game).where(Game.room_id == room_id).order_by(Game.started_at.desc()).limit(1)
    )
    game = game_res.scalar_one_or_none()

    if msg_type in ("location:update", "location:mock_update"):
        is_mock = msg_type == "location:mock_update"
        if is_mock and not is_mock_allowed:
            await websocket.send_json(
                build_event_envelope(
                    "system:error",
                    room_id,
                    {"code": "MOCK_GPS_DISABLED", "message": "Mock GPS bu ortamda devre disidir."},
                )
            )
            return

        # Spectators never publish locations
        if actor.role == PlayerRole.SPECTATOR.value or actor.player_status == PlayerStatus.SPECTATING.value:
            return

        # Rate limit location updates (e.g. max 10 per 10 seconds)
        if not await store.check_rate_limit(f"ws_loc:{room_id}:{user_id}", limit=12, window_seconds=10):
            return

        try:
            lat = float(raw_msg["lat"])
            lng = float(raw_msg["lng"])
            accuracy = float(raw_msg.get("accuracy", 15.0))
        except (KeyError, TypeError, ValueError):
            return

        if not validate_lat_lng(lat, lng) or accuracy < 0:
            return

        heading = float(raw_msg["heading"]) if raw_msg.get("heading") is not None else None
        speed = float(raw_msg["speed"]) if raw_msg.get("speed") is not None else None
        client_ts = int(raw_msg["client_timestamp"]) if raw_msg.get("client_timestamp") is not None else None

        now_dt = datetime.now(timezone.utc)
        now_ts = now_dt.timestamp()

        # Seeker locked during HIDING phase
        if game and game.status == GameStatus.HIDING.value and actor.role == PlayerRole.SEEKER.value:
            prev = await store.get_location(room_id, user_id)
            if prev is not None:
                from backend.game.geo import haversine_meters

                moved = haversine_meters(prev.lat, prev.lng, lat, lng)
                if moved > 15.0:
                    await websocket.send_json(
                        build_event_envelope(
                            "system:warning",
                            room_id,
                            {
                                "code": "SEEKER_LOCKED_IN_HIDING",
                                "message": "Saklanma suresi boyunca ebe hareket edemez.",
                            },
                        )
                    )
                    return

        prev_loc = await store.get_location(room_id, user_id)
        accepted, risk_delta, flags = evaluate_location_anti_cheat(
            prev_loc, lat, lng, accuracy, client_ts, now_ts
        )
        if risk_delta > 0:
            usr_res = await db.execute(select(User).where(User.id == user_id))
            usr = usr_res.scalar_one_or_none()
            if usr:
                usr.risk_score += risk_delta
        if not accepted:
            await websocket.send_json(
                build_event_envelope(
                    "system:warning",
                    room_id,
                    {"code": "LOCATION_ANOMALY", "message": "Konum sicramasi tespit edildi ve reddedildi.", "flags": flags},
                )
            )
            await db.commit()
            return

        config_snapshot = game.config_snapshot if game else {}
        ttl = int(config_snapshot.get("location", {}).get("location_timeout_seconds", default_ttl))
        loc = EphemeralLocation(
            user_id=user_id,
            room_id=room_id,
            lat=lat,
            lng=lng,
            accuracy=accuracy,
            heading=heading,
            speed=speed,
            received_at=now_ts,
            expires_at=now_ts + ttl,
            is_mock=is_mock,
        )
        await store.set_location(loc, ttl_seconds=ttl)

        actor.last_seen_at = now_dt

        # Check checkpoint claim if game is ACTIVE
        if game and game.status == GameStatus.ACTIVE.value and actor.role == PlayerRole.HIDER.value:
            cp_res = await db.execute(
                select(GameArea).where(
                    GameArea.parent_area_id == room.area_id,
                    GameArea.area_type == AreaType.CHECKPOINT.value,
                    GameArea.is_active.is_(True),
                )
            )
            active_cps = compute_active_checkpoints(
                list(cp_res.scalars().all()),
                game.started_at,
                game.total_paused_seconds,
                config_snapshot,
                now=now_dt,
            )
            reached = find_reached_checkpoint(lat, lng, active_cps)
            if reached:
                runtime = dict(game.runtime_state_json or {})
                claims = dict(runtime.get("checkpoint_claims", {}))
                key = f"{reached['id']}:{reached['cycle_index']}:{user_id}"
                player_total_key = f"total:{reached['id']}:{user_id}"
                max_reuses = int(config_snapshot.get("checkpoint", {}).get("max_reuses_per_player", 1))
                if key not in claims and int(claims.get(player_total_key, 0)) < max_reuses:
                    claims[key] = now_dt.isoformat()
                    claims[player_total_key] = int(claims.get(player_total_key, 0)) + 1
                    runtime["checkpoint_claims"] = claims
                    game.runtime_state_json = runtime
                    actor.checkpoints_reached += 1
                    ev_id = str(uuid.uuid4())
                    db.add(
                        GameEvent(
                            event_id=ev_id,
                            room_id=room_id,
                            game_id=game.id,
                            event_type="game:checkpoint_claimed",
                            actor_user_id=user_id,
                            payload_json={
                                "checkpoint_id": reached["id"],
                                "checkpoint_name": reached["name"],
                                "reward_effect": reached["reward_effect"],
                            },
                        )
                    )
                    await broadcaster.broadcast_room_event(
                        room_id,
                        "game:checkpoint_claimed",
                        {
                            "user_id": user_id,
                            "checkpoint_id": reached["id"],
                            "checkpoint_name": reached["name"],
                            "reward_effect": reached["reward_effect"],
                        },
                        event_id=ev_id,
                    )

        await db.commit()

        await broadcaster.broadcast_location_filtered(
            room_id=room_id,
            game_status=game.status if game else room.status,
            config_snapshot=config_snapshot,
            players_by_id=players_by_id,
            target_user_id=user_id,
            lat=lat,
            lng=lng,
            accuracy=accuracy,
            heading=heading,
            speed=speed,
            received_at_ts=now_ts,
        )
        return

    if msg_type == "player:ready":
        if room.status != GameStatus.LOBBY.value:
            return
        ready = bool(raw_msg.get("ready", True))
        actor.player_status = PlayerStatus.READY.value if ready else PlayerStatus.WAITING.value
        actor.ready_at = datetime.now(timezone.utc) if ready else None
        await db.commit()
        await broadcaster.broadcast_room_event(
            room_id,
            "player:ready_changed",
            {"user_id": user_id, "player_status": actor.player_status},
        )
        return

    if msg_type == "player:team_select":
        if room.status != GameStatus.LOBBY.value:
            return
        team_raw = str(raw_msg.get("team", TeamType.NONE.value))
        if team_raw not in (TeamType.HUNTERS.value, TeamType.HIDERS.value, TeamType.NONE.value):
            return
        actor.team = team_raw
        await db.commit()
        await broadcaster.broadcast_room_event(
            room_id,
            "player:team_changed",
            {"user_id": user_id, "team": actor.team},
        )
        return

    if msg_type == "game:catch_attempt":
        if not game:
            return
        try:
            target_id = int(raw_msg["target_user_id"])
        except (KeyError, TypeError, ValueError):
            return
        try:
            outcome = await execute_capture(
                db=db,
                store=store,
                room=room,
                game=game,
                actor_user_id=user_id,
                target_user_id=target_id,
                event_id=raw_msg.get("event_id"),
            )
            await broadcaster.broadcast_room_event(
                room_id,
                "game:caught",
                {
                    "actor_user_id": outcome.actor_user_id,
                    "target_user_id": outcome.target_user_id,
                    "distance_meters": outcome.distance_meters,
                    "infected": outcome.infected,
                    "new_target_role": outcome.new_target_role,
                    "new_target_status": outcome.new_target_status,
                    "remaining_hiders": outcome.remaining_hiders,
                },
                event_id=outcome.event_id,
            )
            if outcome.game_finished:
                await broadcaster.broadcast_room_event(
                    room_id,
                    "game:finished",
                    {
                        "winner_team": outcome.winner_team,
                        "winner_user_id": outcome.winner_user_id,
                        "finish_reason": outcome.finish_reason,
                    },
                )
        except CaptureError as exc:
            await websocket.send_json(
                build_event_envelope("system:error", room_id, {"code": exc.code, "message": exc.message})
            )
        return

    if msg_type == "game:ping":
        if not game or game.status not in (GameStatus.HIDING.value, GameStatus.ACTIVE.value):
            return
        if actor.role == PlayerRole.SPECTATOR.value:
            return
        ping_cfg = game.config_snapshot.get("ping", {})
        if not ping_cfg.get("enabled", True):
            return

        cd = int(ping_cfg.get("cooldown_per_player_seconds", 30))
        if not await store.check_rate_limit(f"ping_cd:{room_id}:{user_id}", limit=1, window_seconds=cd):
            await websocket.send_json(
                build_event_envelope("system:warning", room_id, {"code": "PING_COOLDOWN", "message": "Yeni sinyal icin bekleme suresi dolmadi."})
            )
            return

        loc = await store.get_location(room_id, user_id)
        if not loc:
            await websocket.send_json(
                build_event_envelope("system:warning", room_id, {"code": "NO_LOCATION", "message": "Sinyal gondermek icin konum gereklidir."})
            )
            return

        exact = bool(ping_cfg.get("exact_location", False))
        approx_radius = float(ping_cfg.get("approximate_radius_meters", 60.0))
        if exact:
            plat, plng = loc.lat, loc.lng
            radius = 12.0
        else:
            plat, plng = approximate_circle_for_ping(loc.lat, loc.lng, approx_radius)
            radius = approx_radius

        max_len = int(ping_cfg.get("max_text_length", 80))
        msg_text = str(raw_msg.get("message", "")).strip()[:max_len]
        dur = int(ping_cfg.get("visibility_duration_seconds", 15))
        ping_id = str(uuid.uuid4())
        ping_payload = {
            "ping_id": ping_id,
            "user_id": user_id,
            "lat": plat,
            "lng": plng,
            "radius_meters": radius,
            "exact": exact,
            "message": msg_text,
            "expires_at": (datetime.now(timezone.utc) + timedelta(seconds=dur)).isoformat(),
        }
        await store.set_ping(room_id, ping_id, ping_payload, ttl_seconds=dur)
        await broadcaster.broadcast_room_event(room_id, "game:ping", ping_payload, event_id=ping_id)
        return

    if msg_type == "chat:send":
        if not await store.check_rate_limit(f"chat_rl:{room_id}:{user_id}", limit=6, window_seconds=15):
            return
        text = str(raw_msg.get("message", "")).strip()[:160]
        reaction_icon = str(raw_msg.get("reaction_icon", "")).strip()[:32]
        if not text and not reaction_icon:
            return
        usr_res = await db.execute(select(User).where(User.id == user_id))
        usr = usr_res.scalar_one_or_none()
        ev_id = str(uuid.uuid4())
        payload = {
            "user_id": user_id,
            "display_name": usr.display_name if usr else f"Oyuncu {user_id}",
            "role": actor.role,
            "message": text,
            "reaction_icon": reaction_icon or None,
        }
        db.add(
            GameEvent(
                event_id=ev_id,
                room_id=room_id,
                game_id=game.id if game else None,
                event_type="chat:message",
                actor_user_id=user_id,
                payload_json=payload,
            )
        )
        await db.commit()
        await broadcaster.broadcast_room_event(room_id, "chat:message", payload, event_id=ev_id)
        return

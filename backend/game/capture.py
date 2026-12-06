from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.game.geo import haversine_meters
from backend.game.state_machine import assert_transition
from backend.models.enums import GameMode, GameStatus, PlayerRole, PlayerStatus, TeamType
from backend.models.game import Game, GameEvent
from backend.models.room import Room, RoomPlayer
from backend.redis_store import EphemeralService


class CaptureError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class CaptureOutcome:
    event_id: str
    actor_user_id: int
    target_user_id: int
    distance_meters: float
    infected: bool
    new_target_role: str
    new_target_status: str
    remaining_hiders: int
    game_finished: bool
    winner_team: str | None
    winner_user_id: int | None
    finish_reason: str | None


async def execute_capture(
    db: AsyncSession,
    store: EphemeralService,
    room: Room,
    game: Game,
    actor_user_id: int,
    target_user_id: int,
    event_id: str | None = None,
) -> CaptureOutcome:
    if game.status != GameStatus.ACTIVE.value:
        raise CaptureError("GAME_NOT_ACTIVE", "Yakalama yalnizca aktif oyun asamasinda yapilabilir.")

    if actor_user_id == target_user_id:
        raise CaptureError("SELF_CAPTURE", "Oyuncu kendisini yakalayamaz.")

    ev_id = event_id or str(uuid.uuid4())
    # Idempotency check
    existing_ev = await db.execute(select(GameEvent).where(GameEvent.event_id == ev_id))
    if existing_ev.scalar_one_or_none():
        raise CaptureError("DUPLICATE_EVENT", "Bu yakalama olayi zaten islendi.")

    players_res = await db.execute(select(RoomPlayer).where(RoomPlayer.room_id == room.id))
    players = {p.user_id: p for p in players_res.scalars().all()}

    actor = players.get(actor_user_id)
    target = players.get(target_user_id)
    if not actor or not target:
        raise CaptureError("NOT_IN_ROOM", "Oyuncular bu odada bulunamadi.")

    if actor.role != PlayerRole.SEEKER.value or actor.player_status != PlayerStatus.ACTIVE.value:
        raise CaptureError("INVALID_ACTOR_ROLE", "Yalnizca aktif ebe veya avci yakalama yapabilir.")

    if target.role != PlayerRole.HIDER.value or target.player_status != PlayerStatus.ACTIVE.value:
        raise CaptureError("TARGET_NOT_CAPTURABLE", "Hedef oyuncu yakalanabilir durumda degil.")

    capture_cfg: dict[str, Any] = game.config_snapshot.get("capture", {})
    general_cfg: dict[str, Any] = game.config_snapshot.get("general", {})
    end_cfg: dict[str, Any] = game.config_snapshot.get("end_conditions", {})

    cooldown_sec = int(capture_cfg.get("attempt_cooldown_seconds", 5))
    cd_key = f"capture_cd:{room.id}:{actor_user_id}"
    if not await store.check_rate_limit(cd_key, limit=1, window_seconds=max(1, cooldown_sec)):
        raise CaptureError("CAPTURE_COOLDOWN", "Yakalama denemeleri arasinda bekleme suresi dolmadi.")

    locked = await store.acquire_catch_lock(room.id, target_user_id, actor_user_id)
    if not locked:
        raise CaptureError("CAPTURE_LOCKED", "Bu hedef icin eszamanli bir yakalama islemi suruyor.")

    try:
        actor_loc = await store.get_location(room.id, actor_user_id)
        target_loc = await store.get_location(room.id, target_user_id)
        if not actor_loc or not target_loc:
            raise CaptureError("MISSING_LOCATION", "Her iki oyuncunun da guncel konumu bulunmalidir.")

        now_ts = datetime.now(timezone.utc).timestamp()
        max_age = float(capture_cfg.get("max_location_age_seconds", 15))
        if (now_ts - actor_loc.received_at) > max_age or (now_ts - target_loc.received_at) > max_age:
            raise CaptureError("STALE_LOCATION", "Konumlardan biri yakalama icin cok eski.")

        max_acc = float(capture_cfg.get("max_gps_accuracy_meters", 50.0))
        if actor_loc.accuracy > max_acc or target_loc.accuracy > max_acc:
            raise CaptureError("LOW_ACCURACY", "GPS dogrulugu yakalama esiginin disinda.")

        dist = haversine_meters(actor_loc.lat, actor_loc.lng, target_loc.lat, target_loc.lng)
        max_dist = float(capture_cfg.get("capture_distance_meters", 12.0))
        if dist > max_dist:
            raise CaptureError(
                "OUT_OF_RANGE",
                f"Yakalama mesafesi disinda ({round(dist, 1)} m > {max_dist} m).",
            )

        now = datetime.now(timezone.utc)
        infection = bool(general_cfg.get("infection_enabled", False)) or game.game_mode == GameMode.INFECTION.value
        spectator_enabled = bool(general_cfg.get("spectator_mode_enabled", True))

        target.caught_at = now
        target.caught_by = actor_user_id
        actor.catches_count += 1

        if infection:
            target.role = PlayerRole.SEEKER.value
            target.team = TeamType.HUNTERS.value
            target.player_status = PlayerStatus.ACTIVE.value
        elif spectator_enabled:
            target.role = PlayerRole.SPECTATOR.value
            target.team = TeamType.NONE.value
            target.player_status = PlayerStatus.SPECTATING.value
            await store.delete_location(room.id, target_user_id)
        else:
            target.player_status = PlayerStatus.CAUGHT.value
            await store.delete_location(room.id, target_user_id)

        remaining_hiders_list = [
            p
            for p in players.values()
            if p.role == PlayerRole.HIDER.value and p.player_status == PlayerStatus.ACTIVE.value
        ]
        remaining_count = len(remaining_hiders_list)

        db.add(
            GameEvent(
                event_id=ev_id,
                room_id=room.id,
                game_id=game.id,
                event_type="game:caught",
                actor_user_id=actor_user_id,
                target_user_id=target_user_id,
                payload_json={
                    "distance_meters": round(dist, 2),
                    "infected": infection,
                    "new_role": target.role,
                    "new_status": target.player_status,
                    "remaining_hiders": remaining_count,
                },
            )
        )

        # Priority-ordered end condition resolution
        game_finished = False
        winner_team: str | None = None
        winner_user_id: int | None = None
        finish_reason: str | None = None

        if remaining_count == 0 and end_cfg.get("end_on_all_hiders_caught", True):
            game_finished = True
            winner_team = TeamType.HUNTERS.value
            finish_reason = "ALL_HIDERS_CAUGHT"
        elif remaining_count == 1 and end_cfg.get("end_on_last_hider_wins", False):
            game_finished = True
            last_hider = remaining_hiders_list[0]
            winner_team = TeamType.HIDERS.value
            winner_user_id = last_hider.user_id
            finish_reason = "LAST_HIDER_WINS"

        if game_finished:
            assert_transition(game.status, GameStatus.FINISHED)
            game.status = GameStatus.FINISHED.value
            game.finished_at = now
            game.winner_team = winner_team
            game.winner_user_id = winner_user_id
            game.finish_reason = finish_reason
            room.status = GameStatus.FINISHED.value
            db.add(
                GameEvent(
                    event_id=str(uuid.uuid4()),
                    room_id=room.id,
                    game_id=game.id,
                    event_type="game:finished",
                    actor_user_id=actor_user_id,
                    target_user_id=winner_user_id,
                    payload_json={
                        "winner_team": winner_team,
                        "winner_user_id": winner_user_id,
                        "finish_reason": finish_reason,
                    },
                )
            )

        await db.commit()

        if game_finished and game.config_snapshot.get("location", {}).get("delete_locations_after_game", True):
            await store.clear_room_locations(room.id)

        return CaptureOutcome(
            event_id=ev_id,
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            distance_meters=round(dist, 2),
            infected=infection,
            new_target_role=target.role,
            new_target_status=target.player_status,
            remaining_hiders=remaining_count,
            game_finished=game_finished,
            winner_team=winner_team,
            winner_user_id=winner_user_id,
            finish_reason=finish_reason,
        )
    finally:
        await store.release_catch_lock(room.id, target_user_id, actor_user_id)

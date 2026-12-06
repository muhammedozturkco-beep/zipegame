from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.rbac import get_current_user
from backend.db import get_db
from backend.game.capture import CaptureError, execute_capture
from backend.game.engine import start_game_for_room
from backend.game.state_machine import InvalidStateTransitionError, assert_transition
from backend.models.enums import GameStatus, TeamType
from backend.models.game import Game, GameEvent
from backend.models.room import Room
from backend.models.user import User
from backend.realtime.broadcaster import get_broadcaster
from backend.redis_store import get_ephemeral_store
from backend.schemas.common import CatchAttemptRequest, GameStartRequest

router = APIRouter(tags=["Games"])


@router.post("/api/rooms/{room_id}/start")
async def start_room_game(
    room_id: str,
    body: GameStartRequest | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(select(Room).where(Room.id == room_id))
    room = res.scalar_one_or_none()
    if not room:
        raise HTTPException(status_code=404, detail="Oda bulunamadi.")
    if room.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Oyunu yalnizca oda sahibi baslatabilir.")

    try:
        game = await start_game_for_room(
            db,
            room,
            actor_user_id=user.id,
            require_all_ready=body.require_all_ready if body else False,
            explicit_seekers=body.seeker_user_ids if body else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await get_broadcaster().broadcast_room_event(
        room.id,
        "game:countdown",
        {
            "game_id": game.id,
            "status": game.status,
            "phase_ends_at": game.phase_ends_at.isoformat() if game.phase_ends_at else None,
        },
    )
    return {
        "game_id": game.id,
        "status": game.status,
        "phase_ends_at": game.phase_ends_at.isoformat() if game.phase_ends_at else None,
    }


@router.post("/api/games/{game_id}/pause")
async def pause_game(
    game_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(select(Game).where(Game.id == game_id))
    game = res.scalar_one_or_none()
    if not game:
        raise HTTPException(status_code=404, detail="Oyun bulunamadi.")

    room_res = await db.execute(select(Room).where(Room.id == game.room_id))
    room = room_res.scalar_one_or_none()
    if not room or room.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Oyunu yalnizca oda sahibi duraklatabilir.")

    try:
        assert_transition(game.status, GameStatus.PAUSED)
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    now = datetime.now(timezone.utc)
    runtime = dict(game.runtime_state_json or {})
    runtime["paused_from_status"] = game.status
    game.runtime_state_json = runtime
    game.status = GameStatus.PAUSED.value
    game.paused_at = now
    room.status = GameStatus.PAUSED.value

    ev_id = str(uuid.uuid4())
    db.add(
        GameEvent(
            event_id=ev_id,
            room_id=room.id,
            game_id=game.id,
            event_type="game:paused",
            actor_user_id=user.id,
            payload_json={"by": "OWNER"},
        )
    )
    await db.commit()
    await get_broadcaster().broadcast_room_event(room.id, "game:paused", {"game_id": game.id, "by": "OWNER"}, event_id=ev_id)
    return {"game_id": game.id, "status": game.status}


@router.post("/api/games/{game_id}/resume")
async def resume_game(
    game_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(select(Game).where(Game.id == game_id))
    game = res.scalar_one_or_none()
    if not game or game.status != GameStatus.PAUSED.value:
        raise HTTPException(status_code=400, detail="Oyun duraklatilmis durumda degil.")

    room_res = await db.execute(select(Room).where(Room.id == game.room_id))
    room = room_res.scalar_one_or_none()
    if not room or room.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Oyunu yalnizca oda sahibi surdurebilir.")

    now = datetime.now(timezone.utc)
    paused_sec = 0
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

    assert_transition(game.status, resume_to)
    game.status = resume_to
    game.paused_at = None
    room.status = resume_to

    ev_id = str(uuid.uuid4())
    db.add(
        GameEvent(
            event_id=ev_id,
            room_id=room.id,
            game_id=game.id,
            event_type="game:resumed",
            actor_user_id=user.id,
            payload_json={"status": resume_to, "paused_seconds": paused_sec},
        )
    )
    await db.commit()
    await get_broadcaster().broadcast_room_event(
        room.id,
        "game:resumed",
        {
            "game_id": game.id,
            "status": game.status,
            "phase_ends_at": game.phase_ends_at.isoformat() if game.phase_ends_at else None,
        },
        event_id=ev_id,
    )
    return {"game_id": game.id, "status": game.status}


@router.post("/api/games/{game_id}/finish")
async def finish_game_by_owner(
    game_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(select(Game).where(Game.id == game_id))
    game = res.scalar_one_or_none()
    if not game:
        raise HTTPException(status_code=404, detail="Oyun bulunamadi.")

    room_res = await db.execute(select(Room).where(Room.id == game.room_id))
    room = room_res.scalar_one_or_none()
    if not room or room.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Oyunu yalnizca oda sahibi sonlandirabilir.")

    if not game.config_snapshot.get("end_conditions", {}).get("allow_owner_finish", True):
        raise HTTPException(status_code=403, detail="Oda sahibinin oyunu erken bitirmesi bu profilde kapali.")

    try:
        assert_transition(game.status, GameStatus.FINISHED)
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    now = datetime.now(timezone.utc)
    game.status = GameStatus.FINISHED.value
    game.finished_at = now
    game.winner_team = TeamType.NONE.value
    game.finish_reason = "OWNER_FINISHED"
    room.status = GameStatus.FINISHED.value

    ev_id = str(uuid.uuid4())
    db.add(
        GameEvent(
            event_id=ev_id,
            room_id=room.id,
            game_id=game.id,
            event_type="game:finished",
            actor_user_id=user.id,
            payload_json={"finish_reason": "OWNER_FINISHED"},
        )
    )
    await db.commit()
    await get_ephemeral_store().clear_room_locations(room.id)
    await get_broadcaster().broadcast_room_event(
        room.id,
        "game:finished",
        {"winner_team": TeamType.NONE.value, "finish_reason": "OWNER_FINISHED"},
        event_id=ev_id,
    )
    return {"game_id": game.id, "status": game.status}


@router.post("/api/games/{game_id}/catch")
async def attempt_catch_rest(
    game_id: str,
    body: CatchAttemptRequest,
    user: User = Depends(get_current_user),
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

    try:
        outcome = await execute_capture(
            db=db,
            store=get_ephemeral_store(),
            room=room,
            game=game,
            actor_user_id=user.id,
            target_user_id=body.target_user_id,
            event_id=body.event_id,
        )
    except CaptureError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc

    broadcaster = get_broadcaster()
    await broadcaster.broadcast_room_event(
        room.id,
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
            room.id,
            "game:finished",
            {
                "winner_team": outcome.winner_team,
                "winner_user_id": outcome.winner_user_id,
                "finish_reason": outcome.finish_reason,
            },
        )
    return {
        "event_id": outcome.event_id,
        "distance_meters": outcome.distance_meters,
        "infected": outcome.infected,
        "remaining_hiders": outcome.remaining_hiders,
        "game_finished": outcome.game_finished,
    }

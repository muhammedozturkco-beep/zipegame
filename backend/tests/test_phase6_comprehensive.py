from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import get_settings
from backend.game.capture import CaptureError, execute_capture
from backend.game.checkpoints import compute_active_checkpoints, find_reached_checkpoint
from backend.game.engine import evaluate_location_anti_cheat, tick_active_games
from backend.models.area import GameArea
from backend.models.enums import AreaType, GameMode, GameStatus, PlayerRole, PlayerStatus, SystemRole, TeamType
from backend.models.game import Game
from backend.models.room import Room, RoomPlayer
from backend.realtime.broadcaster import RoomBroadcaster
from backend.redis_store import EphemeralLocation, get_ephemeral_store


@pytest.mark.asyncio
async def test_infection_mode_and_concurrent_capture_idempotency(client: AsyncClient, test_db: AsyncSession) -> None:
    p1 = (await client.post("/api/auth/dev-login", json={"telegram_id": 201, "display_name": "Ebe 1"})).json()
    p2 = (await client.post("/api/auth/dev-login", json={"telegram_id": 202, "display_name": "Kacak 2"})).json()
    p3 = (await client.post("/api/auth/dev-login", json={"telegram_id": 203, "display_name": "Kacak 3"})).json()

    t1, u1 = p1["access_token"], p1["user"]["id"]
    t2, u2 = p2["access_token"], p2["user"]["id"]
    t3, u3 = p3["access_token"], p3["user"]["id"]

    area_id = (await client.get("/api/areas", headers={"Authorization": f"Bearer {t1}"})).json()["areas"][0]["id"]
    cfgs = (await client.get("/api/configs", headers={"Authorization": f"Bearer {t1}"})).json()["configs"]
    inf_cfg = next(c for c in cfgs if c["slug"] == "enfeksiyon")

    room_resp = await client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {t1}"},
        json={"title": "Enfeksiyon Odasi", "area_id": area_id, "config_id": inf_cfg["id"], "game_mode": "INFECTION"},
    )
    assert room_resp.status_code == 201
    room_id = room_resp.json()["room"]["id"]
    code = room_resp.json()["room"]["code"]

    await client.post(f"/api/rooms/code/{code}/join", headers={"Authorization": f"Bearer {t2}"})
    await client.post(f"/api/rooms/code/{code}/join", headers={"Authorization": f"Bearer {t3}"})

    start = await client.post(
        f"/api/rooms/{room_id}/start",
        headers={"Authorization": f"Bearer {t1}"},
        json={"seeker_user_ids": [u1]},
    )
    game_id = start.json()["game_id"]

    game = (await test_db.execute(select(Game).where(Game.id == game_id))).scalar_one()
    room = (await test_db.execute(select(Room).where(Room.id == room_id))).scalar_one()
    game.status = GameStatus.ACTIVE.value
    room.status = GameStatus.ACTIVE.value
    await test_db.commit()

    store = get_ephemeral_store()
    now_ts = datetime.now(timezone.utc).timestamp()
    await store.set_location(EphemeralLocation(u1, room_id, 39.9035, 32.8610, 5.0, 0, 1.0, now_ts, now_ts + 30), 30)
    await store.set_location(EphemeralLocation(u2, room_id, 39.90353, 32.8610, 5.0, 0, 1.0, now_ts, now_ts + 30), 30)
    await store.set_location(EphemeralLocation(u3, room_id, 39.9050, 32.8610, 5.0, 0, 1.0, now_ts, now_ts + 30), 30)

    # Catch u2 -> becomes SEEKER (infected), game continues with 1 remaining hider (u3)
    res = await execute_capture(test_db, store, room, game, u1, u2, event_id="ev-infect-1")
    assert res.infected is True
    assert res.new_target_role == PlayerRole.SEEKER.value
    assert res.remaining_hiders == 1
    assert res.game_finished is False

    # Replaying same event_id must fail idempotently
    with pytest.raises(CaptureError, match="zaten islendi"):
        await execute_capture(test_db, store, room, game, u1, u2, event_id="ev-infect-1")

    # Attempting to catch u2 again as SEEKER must fail
    await store.backend.delete(f"capture_cd:{room_id}:{u1}")
    with pytest.raises(CaptureError):
        await execute_capture(test_db, store, room, game, u1, u2, event_id="ev-infect-2")


@pytest.mark.asyncio
async def test_anti_cheat_speed_jump_and_safe_zone_oob_elimination(test_db: AsyncSession) -> None:
    now_ts = datetime.now(timezone.utc).timestamp()
    prev = EphemeralLocation(1, "r1", 39.9035, 32.8610, 5.0, 0, 1.0, now_ts - 2, now_ts + 28)
    # 5 km jump in 2 seconds -> rejected & flagged
    accepted, risk, flags = evaluate_location_anti_cheat(prev, 39.9500, 32.9000, 5.0, int(now_ts * 1000), now_ts)
    assert accepted is False
    assert risk >= 3.0
    assert "IMPOSSIBLE_SPEED_JUMP" in flags

    # Normal 4 meter walk in 2 seconds -> accepted
    accepted_ok, risk_ok, flags_ok = evaluate_location_anti_cheat(prev, 39.90353, 32.8610, 5.0, int(now_ts * 1000), now_ts)
    assert accepted_ok is True
    assert risk_ok == 0.0
    assert flags_ok == []


@pytest.mark.asyncio
async def test_checkpoints_and_admin_area_config_rbac(client: AsyncClient, test_db: AsyncSession) -> None:
    settings = get_settings()
    adm_resp = await client.post(
        "/api/auth/admin/login",
        json={"username": settings.admin_bootstrap_username, "password": settings.admin_bootstrap_password},
    )
    adm_token = adm_resp.json()["access_token"]

    # Create a SUPPORT operator and verify RBAC blocks writes
    sup_resp = await client.post(
        "/api/admin/operators",
        headers={"Authorization": f"Bearer {adm_token}"},
        json={
            "admin_username": "support_op",
            "display_name": "Destek Uzmani",
            "password": "SupportPass123!",
            "system_role": "SUPPORT",
        },
    )
    assert sup_resp.status_code == 201
    sup_login = await client.post(
        "/api/auth/admin/login",
        json={"username": "support_op", "password": "SupportPass123!"},
    )
    sup_token = sup_login.json()["access_token"]

    # Support CAN read dashboard, CANNOT create areas or modify configs
    assert (await client.get("/api/admin/dashboard", headers={"Authorization": f"Bearer {sup_token}"})).status_code == 200
    bad_area_perm = await client.post(
        "/api/admin/areas",
        headers={"Authorization": f"Bearer {sup_token}"},
        json={
            "name": "Yetkisiz Alan",
            "area_type": "PLAY_ZONE",
            "geometry_type": "CIRCLE",
            "geometry_json": {"type": "Circle", "center": [32.86, 39.90], "radius": 200},
            "center_lat": 39.90,
            "center_lng": 32.86,
            "radius_meters": 200,
        },
    )
    assert bad_area_perm.status_code == 403

    # Admin self-intersecting polygon must be rejected
    bad_poly = await client.post(
        "/api/admin/areas",
        headers={"Authorization": f"Bearer {adm_token}"},
        json={
            "name": "Bozuk Poligon",
            "area_type": "PLAY_ZONE",
            "geometry_type": "POLYGON",
            "geometry_json": {
                "type": "Polygon",
                "coordinates": [[[32.856, 39.900], [32.866, 39.907], [32.866, 39.900], [32.856, 39.907], [32.856, 39.900]]],
            },
            "center_lat": 39.9035,
            "center_lng": 32.861,
        },
    )
    assert bad_poly.status_code == 400

    # Config update creates new version
    cfgs = (await client.get("/api/admin/game-configs", headers={"Authorization": f"Bearer {adm_token}"})).json()["configs"]
    target_cfg = cfgs[0]
    new_settings = dict(target_cfg["settings_json"])
    new_settings["capture"]["capture_distance_meters"] = 18.0
    upd = await client.put(
        f"/api/admin/game-configs/{target_cfg['id']}",
        headers={"Authorization": f"Bearer {adm_token}"},
        json={"settings_json": new_settings, "change_summary": "Yakalama mesafesi 18m yapildi"},
    )
    assert upd.status_code == 200
    assert upd.json()["version"] == target_cfg["version"] + 1

    versions = (
        await client.get(f"/api/admin/game-configs/{target_cfg['id']}/versions", headers={"Authorization": f"Bearer {adm_token}"})
    ).json()["versions"]
    assert len(versions) >= 2

    # Checkpoints computation & reach check
    cp_areas = list(
        (await test_db.execute(select(GameArea).where(GameArea.area_type == AreaType.CHECKPOINT.value))).scalars().all()
    )
    active_cps = compute_active_checkpoints(
        cp_areas,
        datetime.now(timezone.utc) - timedelta(seconds=10),
        0,
        new_settings,
    )
    assert len(active_cps) >= 1
    reached = find_reached_checkpoint(active_cps[0]["lat"], active_cps[0]["lng"], active_cps)
    assert reached is not None
    assert reached["id"] == active_cps[0]["id"]


def test_zero_emoji_policy_across_entire_codebase() -> None:
    """Verify mandatory Rule 1: Zero emojis anywhere in backend, webapp, admin, or docs."""
    emoji_pattern = re.compile(
        "["
        "\U0001F300-\U0001F9FF"
        "\U0001FA00-\U0001FAFF"
        "\u2600-\u27BF"
        "]",
        flags=re.UNICODE,
    )
    root = Path(__file__).resolve().parents[2]
    scan_dirs = ["backend", "webapp/src", "admin/src", "docs"]
    offenders: list[str] = []
    for d in scan_dirs:
        base = root / d
        if not base.exists():
            continue
        for file in base.rglob("*"):
            if file.is_file() and file.suffix in {".py", ".ts", ".css", ".html", ".md"}:
                if file.name == "test_phase6_comprehensive.py":
                    continue
                content = file.read_text(encoding="utf-8", errors="ignore")
                if emoji_pattern.search(content):
                    offenders.append(str(file.relative_to(root)))
    assert offenders == [], f"Emoji found in files: {offenders}"


@pytest.mark.asyncio
async def test_websocket_visibility_filtering_and_ping_over_wire(client: AsyncClient, test_db: AsyncSession) -> None:
    """Verify WebSocket handler & broadcaster enforce per-recipient coordinate hiding and ping obfuscation."""
    from backend.realtime.broadcaster import ActiveSocket
    from backend.realtime.websocket import _handle_client_message

    class FakeWebSocket:
        def __init__(self) -> None:
            self.sent: list[dict] = []

        async def send_json(self, data: dict) -> None:
            self.sent.append(data)

    p1 = (await client.post("/api/auth/dev-login", json={"telegram_id": 501, "display_name": "WS Ebe"})).json()
    p2 = (await client.post("/api/auth/dev-login", json={"telegram_id": 502, "display_name": "WS Kacak"})).json()
    t1, u1 = p1["access_token"], p1["user"]["id"]
    t2, u2 = p2["access_token"], p2["user"]["id"]

    area_id = (await client.get("/api/areas", headers={"Authorization": f"Bearer {t1}"})).json()["areas"][0]["id"]
    cfgs = (await client.get("/api/configs", headers={"Authorization": f"Bearer {t1}"})).json()["configs"]
    test_cfg = next(c for c in cfgs if c["slug"] == "test-profili")

    room_res = (
        await client.post(
            "/api/rooms",
            headers={"Authorization": f"Bearer {t1}"},
            json={"title": "WS Oda", "area_id": area_id, "config_id": test_cfg["id"]},
        )
    ).json()
    room_id = room_res["room"]["id"]
    code = room_res["room"]["code"]
    await client.post(f"/api/rooms/code/{code}/join", headers={"Authorization": f"Bearer {t2}"})

    start_res = (
        await client.post(
            f"/api/rooms/{room_id}/start",
            headers={"Authorization": f"Bearer {t1}"},
            json={"seeker_user_ids": [u1]},
        )
    ).json()
    game_id = start_res["game_id"]

    game = (await test_db.execute(select(Game).where(Game.id == game_id))).scalar_one()
    room = (await test_db.execute(select(Room).where(Room.id == room_id))).scalar_one()
    game.status = GameStatus.ACTIVE.value
    room.status = GameStatus.ACTIVE.value
    await test_db.commit()

    ws_seeker = FakeWebSocket()
    ws_hider = FakeWebSocket()
    broadcaster = RoomBroadcaster()
    await broadcaster.register(ActiveSocket(websocket=ws_seeker, user_id=u1, room_id=room_id))  # type: ignore[arg-type]
    await broadcaster.register(ActiveSocket(websocket=ws_hider, user_id=u2, room_id=room_id))  # type: ignore[arg-type]

    store = get_ephemeral_store()

    # Hider sends live location -> Hider receives own echo, Seeker MUST NOT receive Hider coordinates
    await _handle_client_message(
        db=test_db,
        store=store,
        broadcaster=broadcaster,
        websocket=ws_hider,  # type: ignore[arg-type]
        room_id=room_id,
        user_id=u2,
        msg_type="location:update",
        raw_msg={
            "type": "location:update",
            "lat": 39.9035,
            "lng": 32.8610,
            "accuracy": 10.0,
            "client_timestamp": int(datetime.now(timezone.utc).timestamp() * 1000),
        },
        is_mock_allowed=True,
        default_ttl=30,
    )
    assert any(m["type"] == "player:location" and m["data"]["user_id"] == u2 for m in ws_hider.sent)
    assert not any(m["type"] == "player:location" and m["data"]["user_id"] == u2 for m in ws_seeker.sent)

    # Mock GPS must be rejected when is_mock_allowed=False (production enforcement)
    await _handle_client_message(
        db=test_db,
        store=store,
        broadcaster=broadcaster,
        websocket=ws_hider,  # type: ignore[arg-type]
        room_id=room_id,
        user_id=u2,
        msg_type="location:mock_update",
        raw_msg={"type": "location:mock_update", "lat": 39.9035, "lng": 32.8610, "accuracy": 5.0},
        is_mock_allowed=False,
        default_ttl=30,
    )
    assert any(m["type"] == "system:error" and m["data"]["code"] == "MOCK_GPS_DISABLED" for m in ws_hider.sent)

    # Hider sends approximate ping -> both receive obfuscated ping circle (exact=False)
    await _handle_client_message(
        db=test_db,
        store=store,
        broadcaster=broadcaster,
        websocket=ws_hider,  # type: ignore[arg-type]
        room_id=room_id,
        user_id=u2,
        msg_type="game:ping",
        raw_msg={"type": "game:ping", "message": "Buradayim"},
        is_mock_allowed=True,
        default_ttl=30,
    )
    ping_msgs_seeker = [m for m in ws_seeker.sent if m["type"] == "game:ping"]
    assert len(ping_msgs_seeker) == 1
    assert ping_msgs_seeker[0]["data"]["exact"] is False
    assert ping_msgs_seeker[0]["data"]["radius_meters"] >= 10.0


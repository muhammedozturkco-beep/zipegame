from __future__ import annotations

from datetime import datetime, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.game.capture import CaptureError, execute_capture
from backend.models.enums import GameStatus, PlayerRole
from backend.models.game import Game
from backend.models.room import Room, RoomPlayer
from backend.redis_store import EphemeralLocation, get_ephemeral_store
from sqlalchemy import select


@pytest.mark.asyncio
async def test_room_lifecycle_capture_and_visibility(client: AsyncClient, test_db: AsyncSession) -> None:
    # 1. Dev login two players
    r1 = await client.post("/api/auth/dev-login", json={"telegram_id": 101, "display_name": "Ebe Oyuncu"})
    r2 = await client.post("/api/auth/dev-login", json={"telegram_id": 102, "display_name": "Kacak Oyuncu"})
    assert r1.status_code == 200 and r2.status_code == 200
    t1, u1 = r1.json()["access_token"], r1.json()["user"]["id"]
    t2, u2 = r2.json()["access_token"], r2.json()["user"]["id"]

    # 2. List available areas & configs
    areas_resp = await client.get("/api/areas", headers={"Authorization": f"Bearer {t1}"})
    assert areas_resp.status_code == 200
    area_id = areas_resp.json()["areas"][0]["id"]

    cfgs_resp = await client.get("/api/configs", headers={"Authorization": f"Bearer {t1}"})
    assert cfgs_resp.status_code == 200
    test_cfg = next(c for c in cfgs_resp.json()["configs"] if c["slug"] == "test-profili")

    # 3. Attempting to create room OUTSIDE area must fail
    bad_room = await client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {t1}"},
        json={
            "title": "Dis Alan Testi",
            "area_id": area_id,
            "config_id": test_cfg["id"],
            "initial_lat": 41.0,
            "initial_lng": 29.0,
        },
    )
    assert bad_room.status_code == 400

    # 4. Create room INSIDE area
    good_room = await client.post(
        "/api/rooms",
        headers={"Authorization": f"Bearer {t1}"},
        json={
            "title": "Merkez Test Odasi",
            "area_id": area_id,
            "config_id": test_cfg["id"],
            "initial_lat": 39.9035,
            "initial_lng": 32.8610,
        },
    )
    assert good_room.status_code == 201
    room_data = good_room.json()["room"]
    room_id = room_data["id"]
    code = room_data["code"]

    # 5. Player 2 joins via code
    join_resp = await client.post(f"/api/rooms/code/{code}/join", headers={"Authorization": f"Bearer {t2}"})
    assert join_resp.status_code == 200
    assert len(join_resp.json()["players"]) == 2
    # Player list must NEVER contain lat/lng
    for p in join_resp.json()["players"]:
        assert "lat" not in p
        assert "lng" not in p

    # 6. Start game with explicit seeker u1
    start_resp = await client.post(
        f"/api/rooms/{room_id}/start",
        headers={"Authorization": f"Bearer {t1}"},
        json={"seeker_user_ids": [u1]},
    )
    assert start_resp.status_code == 200
    game_id = start_resp.json()["game_id"]

    # Move game into ACTIVE status in DB to test capture & visibility
    game = (await test_db.execute(select(Game).where(Game.id == game_id))).scalar_one()
    room = (await test_db.execute(select(Room).where(Room.id == room_id))).scalar_one()
    game.status = GameStatus.ACTIVE.value
    room.status = GameStatus.ACTIVE.value
    await test_db.commit()

    store = get_ephemeral_store()
    now_ts = datetime.now(timezone.utc).timestamp()

    # Put Seeker & Hider 50m apart first -> capture must fail
    await store.set_location(EphemeralLocation(u1, room_id, 39.9035, 32.8610, 8.0, 0, 1.0, now_ts, now_ts + 30), 30)
    await store.set_location(EphemeralLocation(u2, room_id, 39.9041, 32.8610, 8.0, 0, 1.0, now_ts, now_ts + 30), 30)

    # Check snapshot visibility: Seeker u1 must NOT see Hider u2's location
    snap_seeker = await client.get(f"/api/rooms/{room_id}", headers={"Authorization": f"Bearer {t1}"})
    assert snap_seeker.status_code == 200
    seeker_visible_ids = [loc["user_id"] for loc in snap_seeker.json()["locations"]]
    assert u1 in seeker_visible_ids
    assert u2 not in seeker_visible_ids

    # Check snapshot visibility: Hider u2 CAN see Seeker u1's location
    snap_hider = await client.get(f"/api/rooms/{room_id}", headers={"Authorization": f"Bearer {t2}"})
    assert snap_hider.status_code == 200
    hider_visible_ids = [loc["user_id"] for loc in snap_hider.json()["locations"]]
    assert u1 in hider_visible_ids
    assert u2 in hider_visible_ids

    # Out of range capture rejected
    catch_fail = await client.post(
        f"/api/games/{game_id}/catch",
        headers={"Authorization": f"Bearer {t1}"},
        json={"target_user_id": u2},
    )
    assert catch_fail.status_code == 400

    # Move Hider within 5 meters of Seeker -> capture succeeds (use fresh event_id after cooldown or bypass cooldown via new timestamp)
    await store.set_location(EphemeralLocation(u2, room_id, 39.90354, 32.8610, 8.0, 0, 1.0, now_ts, now_ts + 30), 30)
    # Clear cooldown in test store to verify immediate follow-up capture success
    await store.backend.delete(f"capture_cd:{room_id}:{u1}")

    catch_ok = await client.post(
        f"/api/games/{game_id}/catch",
        headers={"Authorization": f"Bearer {t1}"},
        json={"target_user_id": u2},
    )
    assert catch_ok.status_code == 200
    assert catch_ok.json()["remaining_hiders"] == 0
    assert catch_ok.json()["game_finished"] is True

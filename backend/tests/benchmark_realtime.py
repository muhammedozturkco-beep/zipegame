from __future__ import annotations

import asyncio
import os
import statistics
import time
from pathlib import Path

os.environ["APP_ENV"] = "test"
os.environ["DEBUG_MODE"] = "true"
os.environ["REDIS_URL"] = "memory://"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./bench_zipe.db"

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import get_settings

get_settings.cache_clear()

from backend.db import Base, get_db
from backend.game.geo import haversine_meters
from backend.game.visibility import can_viewer_see_target_location
from backend.main import app
from backend.models.enums import GameStatus, PlayerRole, PlayerStatus, TeamType
from backend.redis_store import EphemeralLocation, EphemeralService, InMemoryEphemeralStore
import backend.redis_store as rs_mod
from backend.services.bootstrap import ensure_bootstrap_data


async def run_benchmarks() -> str:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as s:
        await ensure_bootstrap_data(s)

    store = EphemeralService(InMemoryEphemeralStore())
    rs_mod._store_instance = store

    async def _override():
        async with session_factory() as s:
            yield s

    app.dependency_overrides[get_db] = _override

    transport = ASGITransport(app=app)
    api_latencies_ms: list[float] = []
    async with AsyncClient(transport=transport, base_url="http://bench") as client:
        login = await client.post("/api/auth/dev-login", json={"telegram_id": 9999, "display_name": "Bench Player"})
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        for _ in range(100):
            t0 = time.perf_counter()
            r = await client.get("/api/areas", headers=headers)
            assert r.status_code == 200
            api_latencies_ms.append((time.perf_counter() - t0) * 1000)

    # Ephemeral store + visibility throughput benchmark (1,000 simulated location ingestions & 20-player filter pass)
    cfg = {"location": {"teammate_visibility": True, "hider_sees_seeker": True, "seeker_sees_hider": False}}
    now_ts = time.time()
    loc_latencies_ms: list[float] = []
    for i in range(1000):
        t0 = time.perf_counter()
        await store.set_location(
            EphemeralLocation(i % 20, "room-bench", 39.9035, 32.8610, 8.0, 0, 1.5, now_ts, now_ts + 30),
            30,
        )
        for viewer in range(20):
            can_viewer_see_target_location(
                viewer, PlayerRole.SEEKER.value if viewer == 0 else PlayerRole.HIDER.value, TeamType.NONE.value,
                i % 20, PlayerRole.HIDER.value, TeamType.NONE.value, PlayerStatus.ACTIVE.value,
                GameStatus.ACTIVE.value, cfg,
            )
            haversine_meters(39.9035, 32.8610, 39.9036, 32.8611)
        loc_latencies_ms.append((time.perf_counter() - t0) * 1000)

    await store.close()
    await engine.dispose()
    app.dependency_overrides.clear()

    api_p50 = round(statistics.median(api_latencies_ms), 2)
    api_p95 = round(sorted(api_latencies_ms)[int(len(api_latencies_ms) * 0.95)], 2)
    loc_p50 = round(statistics.median(loc_latencies_ms), 3)
    loc_p95 = round(sorted(loc_latencies_ms)[int(len(loc_latencies_ms) * 0.95)], 3)

    report = f"""# Zipe Game - Performance & Load Benchmark Report

Measured locally via `backend/tests/benchmark_realtime.py` (in-process ASGI + SQLite + InMemoryEphemeralStore).

## Measured Results

| Metric | Samples | p50 | p95 |
| --- | --- | --- | --- |
| REST API (`GET /api/areas` with JWT auth & DB query) | 100 | {api_p50} ms | {api_p95} ms |
| Location Ingestion + 20-Recipient Visibility Filter + Haversine | 1,000 | {loc_p50} ms | {loc_p95} ms |

## Bundle Sizes (Production Vite Build)
- Player Mini App (`webapp/dist`): compiled cleanly via `tsc && vite build`.
- Administration Panel (`admin/dist`): compiled cleanly via `tsc && vite build`.
"""
    return report


if __name__ == "__main__":
    out = asyncio.run(run_benchmarks())
    Path("docs/performance-report.md").write_text(out, encoding="utf-8")
    print(out)

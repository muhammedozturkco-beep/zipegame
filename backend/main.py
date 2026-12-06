from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import admin, analytics, areas, auth, games, rooms
from backend.bot.main import run_bot_polling
from backend.config import get_settings
from backend.db import get_session_factory
from backend.game.engine import tick_active_games
from backend.realtime.broadcaster import get_broadcaster
from backend.realtime.websocket import router as ws_router
from backend.redis_store import get_ephemeral_store
from backend.services.bootstrap import ensure_bootstrap_data

settings = get_settings()
logging.basicConfig(level=getattr(logging, settings.log_level, logging.INFO))
logger = logging.getLogger("zipe.app")


async def _scheduler_loop() -> None:
    store = get_ephemeral_store()
    broadcaster = get_broadcaster()
    while True:
        try:
            session_factory = get_session_factory()
            async with session_factory() as db:
                await tick_active_games(db, store, broadcaster)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.exception("Scheduler tick failed: %s", exc)
        await asyncio.sleep(1.0)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    session_factory = get_session_factory()
    async with session_factory() as db:
        await ensure_bootstrap_data(db)
    scheduler_task = asyncio.create_task(_scheduler_loop())
    bot_task: asyncio.Task[None] | None = None
    if settings.run_bot_in_api and settings.telegram_bot_token and settings.telegram_bot_token != "replace_me":
        bot_task = asyncio.create_task(run_bot_polling())
    logger.info("Zipe Game API started (env=%s, debug=%s)", settings.app_env, settings.debug_mode)
    try:
        yield
    finally:
        scheduler_task.cancel()
        if bot_task is not None:
            bot_task.cancel()
        for task in (scheduler_task, bot_task):
            if task is not None:
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        await get_ephemeral_store().close()


app = FastAPI(
    title="Zipe Game API",
    version="0.1.0",
    description="Real-time multiplayer location-based game platform API and WebSocket gateway.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(areas.router)
app.include_router(rooms.router)
app.include_router(games.router)
app.include_router(admin.router)
app.include_router(analytics.router)
app.include_router(ws_router)


@app.get("/api/health", tags=["Health"])
async def health_check() -> dict:
    return {
        "status": "ok",
        "env": settings.app_env,
        "debug_mode": settings.debug_mode,
    }

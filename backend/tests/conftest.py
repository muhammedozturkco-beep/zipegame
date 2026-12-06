from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

# Ensure test environment settings before importing app modules
os.environ["APP_ENV"] = "test"
os.environ["DEBUG_MODE"] = "true"
os.environ["TELEGRAM_BOT_TOKEN"] = "123456:TEST_BOT_TOKEN_FOR_HMAC"
os.environ["REDIS_URL"] = "memory://"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_zipe.db"

from backend.config import get_settings

get_settings.cache_clear()

from backend.db import Base, get_db
import backend.db as db_mod
from backend.main import app
from backend.redis_store import EphemeralService, InMemoryEphemeralStore
import backend.redis_store as rs_mod
from backend.services.bootstrap import ensure_bootstrap_data


@pytest_asyncio.fixture(scope="function")
async def test_db(tmp_path) -> AsyncGenerator[AsyncSession, None]:
    db_file = tmp_path / "test_zipe.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        await ensure_bootstrap_data(session)

    # Fresh in-memory store per test
    fresh_store = EphemeralService(InMemoryEphemeralStore())
    rs_mod._store_instance = fresh_store

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as s:
            yield s

    app.dependency_overrides[get_db] = _override_get_db
    orig_session_local = db_mod.AsyncSessionLocal
    db_mod.AsyncSessionLocal = session_factory

    async with session_factory() as session:
        yield session

    db_mod.AsyncSessionLocal = orig_session_local
    app.dependency_overrides.clear()
    await fresh_store.close()
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def client(test_db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

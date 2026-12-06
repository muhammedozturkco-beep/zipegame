from __future__ import annotations

import asyncio
import json
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, AsyncIterator

import redis.asyncio as aioredis

from backend.config import get_settings


@dataclass
class EphemeralLocation:
    user_id: int
    room_id: str
    lat: float
    lng: float
    accuracy: float
    heading: float | None
    speed: float | None
    received_at: float
    expires_at: float
    is_mock: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "user_id": self.user_id,
            "room_id": self.room_id,
            "lat": self.lat,
            "lng": self.lng,
            "accuracy": self.accuracy,
            "heading": self.heading,
            "speed": self.speed,
            "received_at": self.received_at,
            "expires_at": self.expires_at,
            "is_mock": self.is_mock,
        }


class InMemoryEphemeralStore:
    """Thread-safe async in-memory store mirroring Redis semantics for local dev/tests."""

    def __init__(self) -> None:
        self._kv: dict[str, tuple[str, float | None]] = {}
        self._locks: dict[str, tuple[str, float]] = {}
        self._rate: dict[str, list[float]] = defaultdict(list)
        self._channels: dict[str, set[asyncio.Queue[str]]] = defaultdict(set)
        self._mutex = asyncio.Lock()

    def _purge_expired(self, key: str) -> None:
        item = self._kv.get(key)
        if item and item[1] is not None and time.time() > item[1]:
            self._kv.pop(key, None)

    async def set_json(self, key: str, value: dict[str, Any], ttl_seconds: int | None = None) -> None:
        async with self._mutex:
            exp = (time.time() + ttl_seconds) if ttl_seconds else None
            self._kv[key] = (json.dumps(value), exp)

    async def get_json(self, key: str) -> dict[str, Any] | None:
        async with self._mutex:
            self._purge_expired(key)
            item = self._kv.get(key)
            if not item:
                return None
            return json.loads(item[0])

    async def delete(self, key: str) -> None:
        async with self._mutex:
            self._kv.pop(key, None)
            self._rate.pop(key, None)

    async def keys_by_prefix(self, prefix: str) -> list[str]:
        async with self._mutex:
            now = time.time()
            result: list[str] = []
            expired: list[str] = []
            for k, (_, exp) in self._kv.items():
                if exp is not None and now > exp:
                    expired.append(k)
                elif k.startswith(prefix):
                    result.append(k)
            for k in expired:
                self._kv.pop(k, None)
            return result

    async def acquire_lock(self, key: str, owner: str, ttl_seconds: int = 5) -> bool:
        async with self._mutex:
            now = time.time()
            existing = self._locks.get(key)
            if existing and existing[1] > now and existing[0] != owner:
                return False
            self._locks[key] = (owner, now + ttl_seconds)
            return True

    async def release_lock(self, key: str, owner: str) -> None:
        async with self._mutex:
            existing = self._locks.get(key)
            if existing and existing[0] == owner:
                self._locks.pop(key, None)

    async def check_rate_limit(self, key: str, limit: int, window_seconds: int) -> bool:
        async with self._mutex:
            now = time.time()
            cutoff = now - window_seconds
            entries = [t for t in self._rate[key] if t > cutoff]
            if len(entries) >= limit:
                self._rate[key] = entries
                return False
            entries.append(now)
            self._rate[key] = entries
            return True

    async def publish(self, channel: str, message: dict[str, Any]) -> None:
        payload = json.dumps(message)
        for queue in list(self._channels.get(channel, set())):
            await queue.put(payload)

    async def subscribe(self, channel: str) -> AsyncIterator[dict[str, Any]]:
        queue: asyncio.Queue[str] = asyncio.Queue()
        self._channels[channel].add(queue)
        try:
            while True:
                raw = await queue.get()
                yield json.loads(raw)
        finally:
            self._channels[channel].discard(queue)

    async def ping_ms(self) -> float:
        t0 = time.perf_counter()
        await asyncio.sleep(0)
        return round((time.perf_counter() - t0) * 1000, 3)

    async def close(self) -> None:
        self._kv.clear()
        self._locks.clear()
        self._rate.clear()


class RedisEphemeralStore:
    """Redis-backed ephemeral state, pub/sub, rate limiting, and atomic locks."""

    def __init__(self, redis_url: str) -> None:
        self._client = aioredis.from_url(redis_url, decode_responses=True)

    async def set_json(self, key: str, value: dict[str, Any], ttl_seconds: int | None = None) -> None:
        raw = json.dumps(value)
        if ttl_seconds:
            await self._client.set(key, raw, ex=ttl_seconds)
        else:
            await self._client.set(key, raw)

    async def get_json(self, key: str) -> dict[str, Any] | None:
        raw = await self._client.get(key)
        return json.loads(raw) if raw else None

    async def delete(self, key: str) -> None:
        await self._client.delete(key)

    async def keys_by_prefix(self, prefix: str) -> list[str]:
        keys: list[str] = []
        async for key in self._client.scan_iter(match=f"{prefix}*"):
            keys.append(key)
        return keys

    async def acquire_lock(self, key: str, owner: str, ttl_seconds: int = 5) -> bool:
        ok = await self._client.set(f"lock:{key}", owner, ex=ttl_seconds, nx=True)
        return bool(ok)

    async def release_lock(self, key: str, owner: str) -> None:
        val = await self._client.get(f"lock:{key}")
        if val == owner:
            await self._client.delete(f"lock:{key}")

    async def check_rate_limit(self, key: str, limit: int, window_seconds: int) -> bool:
        rk = f"rl:{key}"
        count = await self._client.incr(rk)
        if count == 1:
            await self._client.expire(rk, window_seconds)
        return count <= limit

    async def publish(self, channel: str, message: dict[str, Any]) -> None:
        await self._client.publish(channel, json.dumps(message))

    async def subscribe(self, channel: str) -> AsyncIterator[dict[str, Any]]:
        pubsub = self._client.pubsub()
        await pubsub.subscribe(channel)
        try:
            async for item in pubsub.listen():
                if item.get("type") == "message":
                    yield json.loads(item["data"])
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()

    async def ping_ms(self) -> float:
        t0 = time.perf_counter()
        await self._client.ping()
        return round((time.perf_counter() - t0) * 1000, 3)

    async def close(self) -> None:
        await self._client.aclose()


class EphemeralService:
    """High-level ephemeral store operations for live locations, pings, and locks."""

    def __init__(self, backend: InMemoryEphemeralStore | RedisEphemeralStore) -> None:
        self.backend = backend

    @staticmethod
    def _loc_key(room_id: str, user_id: int) -> str:
        return f"loc:{room_id}:{user_id}"

    async def set_location(self, loc: EphemeralLocation, ttl_seconds: int) -> None:
        await self.backend.set_json(self._loc_key(loc.room_id, loc.user_id), loc.to_dict(), ttl_seconds)

    async def get_location(self, room_id: str, user_id: int) -> EphemeralLocation | None:
        data = await self.backend.get_json(self._loc_key(room_id, user_id))
        return EphemeralLocation(**data) if data else None

    async def get_room_locations(self, room_id: str) -> dict[int, EphemeralLocation]:
        keys = await self.backend.keys_by_prefix(f"loc:{room_id}:")
        result: dict[int, EphemeralLocation] = {}
        for k in keys:
            data = await self.backend.get_json(k)
            if data:
                loc = EphemeralLocation(**data)
                result[loc.user_id] = loc
        return result

    async def delete_location(self, room_id: str, user_id: int) -> None:
        await self.backend.delete(self._loc_key(room_id, user_id))

    async def clear_room_locations(self, room_id: str) -> None:
        keys = await self.backend.keys_by_prefix(f"loc:{room_id}:")
        for k in keys:
            await self.backend.delete(k)

    async def acquire_catch_lock(self, room_id: str, target_user_id: int, actor_id: int) -> bool:
        return await self.backend.acquire_lock(f"catch:{room_id}:{target_user_id}", str(actor_id), ttl_seconds=5)

    async def release_catch_lock(self, room_id: str, target_user_id: int, actor_id: int) -> None:
        await self.backend.release_lock(f"catch:{room_id}:{target_user_id}", str(actor_id))

    async def check_rate_limit(self, key: str, limit: int, window_seconds: int) -> bool:
        return await self.backend.check_rate_limit(key, limit, window_seconds)

    async def set_ping(self, room_id: str, ping_id: str, payload: dict[str, Any], ttl_seconds: int) -> None:
        await self.backend.set_json(f"ping:{room_id}:{ping_id}", payload, ttl_seconds)

    async def get_active_pings(self, room_id: str) -> list[dict[str, Any]]:
        keys = await self.backend.keys_by_prefix(f"ping:{room_id}:")
        pings: list[dict[str, Any]] = []
        for k in keys:
            data = await self.backend.get_json(k)
            if data:
                pings.append(data)
        return pings

    async def ping_ms(self) -> float:
        return await self.backend.ping_ms()

    async def close(self) -> None:
        await self.backend.close()


_store_instance: EphemeralService | None = None


def get_ephemeral_store() -> EphemeralService:
    global _store_instance
    if _store_instance is None:
        settings = get_settings()
        if settings.redis_url.startswith("memory://"):
            _store_instance = EphemeralService(InMemoryEphemeralStore())
        else:
            _store_instance = EphemeralService(RedisEphemeralStore(settings.redis_url))
    return _store_instance

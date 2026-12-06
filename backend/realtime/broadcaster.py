from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from fastapi import WebSocket

from backend.game.geo import approximate_circle_for_ping
from backend.game.visibility import can_viewer_see_target_location
from backend.models.room import RoomPlayer
from backend.realtime.events import build_event_envelope


@dataclass
class ActiveSocket:
    websocket: WebSocket
    user_id: int
    room_id: str
    is_admin_observer: bool = False
    admin_exact_allowed: bool = False


class RoomBroadcaster:
    """Manages active WebSocket connections per room and applies per-recipient visibility filtering."""

    def __init__(self) -> None:
        self._rooms: dict[str, list[ActiveSocket]] = defaultdict(list)
        self._sequences: dict[str, int] = defaultdict(int)
        self._lock = asyncio.Lock()

    def _next_seq(self, room_id: str) -> int:
        self._sequences[room_id] += 1
        return self._sequences[room_id]

    async def register(self, conn: ActiveSocket) -> None:
        async with self._lock:
            self._rooms[conn.room_id].append(conn)

    async def unregister(self, conn: ActiveSocket) -> None:
        async with self._lock:
            conns = self._rooms.get(conn.room_id, [])
            self._rooms[conn.room_id] = [c for c in conns if c.websocket is not conn.websocket]
            if not self._rooms[conn.room_id]:
                self._rooms.pop(conn.room_id, None)

    def connection_count(self) -> int:
        return sum(len(v) for v in self._rooms.values())

    def user_connection_count(self, user_id: int) -> int:
        return sum(1 for conns in self._rooms.values() for c in conns if c.user_id == user_id)

    async def send_to_user(
        self,
        room_id: str,
        user_id: int,
        event_type: str,
        data: dict[str, Any],
        event_id: str | None = None,
    ) -> None:
        envelope = build_event_envelope(event_type, room_id, data, sequence=self._next_seq(room_id), event_id=event_id)
        for conn in list(self._rooms.get(room_id, [])):
            if conn.user_id == user_id:
                try:
                    await conn.websocket.send_json(envelope)
                except Exception:
                    await self.unregister(conn)

    async def broadcast_room_event(
        self,
        room_id: str,
        event_type: str,
        data: dict[str, Any],
        event_id: str | None = None,
    ) -> None:
        envelope = build_event_envelope(event_type, room_id, data, sequence=self._next_seq(room_id), event_id=event_id)
        for conn in list(self._rooms.get(room_id, [])):
            try:
                await conn.websocket.send_json(envelope)
            except Exception:
                await self.unregister(conn)

    async def broadcast_location_filtered(
        self,
        room_id: str,
        game_status: str,
        config_snapshot: dict[str, Any],
        players_by_id: dict[int, RoomPlayer],
        target_user_id: int,
        lat: float,
        lng: float,
        accuracy: float,
        heading: float | None,
        speed: float | None,
        received_at_ts: float,
        target_out_of_bounds: bool = False,
    ) -> None:
        """Broadcast player location ONLY to sockets authorized to view it."""
        target = players_by_id.get(target_user_id)
        if not target:
            return

        seq = self._next_seq(room_id)
        for conn in list(self._rooms.get(room_id, [])):
            if conn.is_admin_observer:
                if conn.admin_exact_allowed:
                    payload = {
                        "user_id": target_user_id,
                        "lat": lat,
                        "lng": lng,
                        "accuracy": accuracy,
                        "heading": heading,
                        "speed": speed,
                        "received_at": received_at_ts,
                        "approximate": False,
                    }
                else:
                    alat, alng = approximate_circle_for_ping(lat, lng, 75.0)
                    payload = {
                        "user_id": target_user_id,
                        "lat": alat,
                        "lng": alng,
                        "accuracy": 75.0,
                        "heading": None,
                        "speed": None,
                        "received_at": received_at_ts,
                        "approximate": True,
                    }
                try:
                    await conn.websocket.send_json(
                        build_event_envelope("player:location", room_id, payload, sequence=seq)
                    )
                except Exception:
                    await self.unregister(conn)
                continue

            viewer = players_by_id.get(conn.user_id)
            if not viewer:
                continue

            allowed, approx_only = can_viewer_see_target_location(
                viewer_user_id=viewer.user_id,
                viewer_role=viewer.role,
                viewer_team=viewer.team,
                target_user_id=target.user_id,
                target_role=target.role,
                target_team=target.team,
                target_status=target.player_status,
                game_status=game_status,
                config_snapshot=config_snapshot,
                target_out_of_bounds=target_out_of_bounds,
            )
            if not allowed:
                continue

            if approx_only:
                alat, alng = approximate_circle_for_ping(lat, lng, 80.0)
                payload = {
                    "user_id": target_user_id,
                    "lat": alat,
                    "lng": alng,
                    "accuracy": 80.0,
                    "heading": None,
                    "speed": None,
                    "received_at": received_at_ts,
                    "approximate": True,
                }
            else:
                payload = {
                    "user_id": target_user_id,
                    "lat": lat,
                    "lng": lng,
                    "accuracy": accuracy,
                    "heading": heading,
                    "speed": speed,
                    "received_at": received_at_ts,
                    "approximate": False,
                }

            try:
                await conn.websocket.send_json(
                    build_event_envelope("player:location", room_id, payload, sequence=seq)
                )
            except Exception:
                await self.unregister(conn)


_broadcaster_instance: RoomBroadcaster | None = None


def get_broadcaster() -> RoomBroadcaster:
    global _broadcaster_instance
    if _broadcaster_instance is None:
        _broadcaster_instance = RoomBroadcaster()
    return _broadcaster_instance

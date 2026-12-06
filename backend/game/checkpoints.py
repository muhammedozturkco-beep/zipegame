from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from backend.game.geo import haversine_meters
from backend.models.area import GameArea


def compute_active_checkpoints(
    child_checkpoints: list[GameArea],
    started_at: datetime,
    total_paused_seconds: int,
    config_snapshot: dict[str, Any],
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    cp_cfg = config_snapshot.get("checkpoint", {})
    if not cp_cfg.get("enabled", True) or not child_checkpoints:
        return []

    current_time = now or datetime.now(timezone.utc)
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=timezone.utc)

    elapsed = max(0.0, (current_time - started_at).total_seconds() - total_paused_seconds)
    interval = max(15.0, float(cp_cfg.get("activation_interval_seconds", 120)))
    active_dur = max(15.0, float(cp_cfg.get("active_duration_seconds", 90)))
    max_active = max(1, int(cp_cfg.get("max_active_checkpoints", 2)))
    default_radius = float(cp_cfg.get("radius_meters", 20.0))

    cycle_index = int(elapsed // interval)
    cycle_offset = elapsed % interval
    if cycle_offset > active_dur:
        return []

    expires_at = (current_time + timedelta(seconds=(active_dur - cycle_offset))).isoformat()
    total = len(child_checkpoints)
    active_list: list[dict[str, Any]] = []
    count = min(max_active, total)
    for i in range(count):
        cp = child_checkpoints[(cycle_index + i) % total]
        active_list.append(
            {
                "id": cp.id,
                "name": cp.name,
                "lat": cp.center_lat,
                "lng": cp.center_lng,
                "radius_meters": cp.radius_meters or default_radius,
                "reward_effect": cp_cfg.get("reward_effect", "SCORE_BONUS"),
                "expires_at": expires_at,
                "cycle_index": cycle_index,
            }
        )
    return active_list


def find_reached_checkpoint(
    lat: float,
    lng: float,
    active_checkpoints: list[dict[str, Any]],
) -> dict[str, Any] | None:
    for cp in active_checkpoints:
        dist = haversine_meters(lat, lng, cp["lat"], cp["lng"])
        if dist <= float(cp["radius_meters"]):
            return cp
    return None

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.game.geo import haversine_meters


@dataclass
class SafeZoneState:
    enabled: bool
    is_shrinking_active: bool
    center_lat: float
    center_lng: float
    current_radius_meters: float
    next_radius_meters: float
    final_radius_meters: float
    step_index: int
    next_shrink_at: str | None


def compute_safe_zone_state(
    center_lat: float,
    center_lng: float,
    started_at: datetime,
    total_paused_seconds: int,
    config_snapshot: dict[str, Any],
    now: datetime | None = None,
) -> SafeZoneState:
    sz = config_snapshot.get("safe_zone", {})
    general = config_snapshot.get("general", {})

    enabled = bool(sz.get("enabled", True))
    initial_r = float(sz.get("initial_radius_meters", 500.0))
    final_r = float(sz.get("final_radius_meters", 60.0))

    if not enabled:
        return SafeZoneState(
            enabled=False,
            is_shrinking_active=False,
            center_lat=center_lat,
            center_lng=center_lng,
            current_radius_meters=initial_r,
            next_radius_meters=initial_r,
            final_radius_meters=final_r,
            step_index=0,
            next_shrink_at=None,
        )

    current_time = now or datetime.now(timezone.utc)
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=timezone.utc)

    elapsed_active = max(0.0, (current_time - started_at).total_seconds() - total_paused_seconds)
    total_duration = max(60.0, float(general.get("game_duration_minutes", 20)) * 60.0)
    start_after_pct = float(sz.get("start_after_percent", 40)) / 100.0
    shrink_start_sec = total_duration * start_after_pct
    interval_sec = max(10.0, float(sz.get("shrink_interval_seconds", 60)))

    if elapsed_active < shrink_start_sec:
        seconds_until_start = shrink_start_sec - elapsed_active
        next_at = (current_time + timedelta(seconds=seconds_until_start)).isoformat()
        remaining_duration = max(interval_sec, total_duration - shrink_start_sec)
        total_steps = max(1, int(remaining_duration // interval_sec))
        step_drop = (initial_r - final_r) / total_steps
        return SafeZoneState(
            enabled=True,
            is_shrinking_active=False,
            center_lat=center_lat,
            center_lng=center_lng,
            current_radius_meters=round(initial_r, 1),
            next_radius_meters=round(max(final_r, initial_r - step_drop), 1),
            final_radius_meters=round(final_r, 1),
            step_index=0,
            next_shrink_at=next_at,
        )

    remaining_duration = max(interval_sec, total_duration - shrink_start_sec)
    total_steps = max(1, int(remaining_duration // interval_sec))
    elapsed_in_shrink = elapsed_active - shrink_start_sec
    step_idx = min(total_steps, int(elapsed_in_shrink // interval_sec) + 1)

    step_drop = (initial_r - final_r) / total_steps
    current_r = max(final_r, initial_r - step_drop * step_idx)
    next_r = max(final_r, initial_r - step_drop * min(total_steps, step_idx + 1))

    if step_idx >= total_steps:
        next_at = None
    else:
        next_step_elapsed = shrink_start_sec + step_idx * interval_sec
        next_at = (current_time + timedelta(seconds=max(0.0, next_step_elapsed - elapsed_active))).isoformat()

    return SafeZoneState(
        enabled=True,
        is_shrinking_active=True,
        center_lat=center_lat,
        center_lng=center_lng,
        current_radius_meters=round(current_r, 1),
        next_radius_meters=round(next_r, 1),
        final_radius_meters=round(final_r, 1),
        step_index=step_idx,
        next_shrink_at=next_at,
    )


def is_inside_safe_zone(lat: float, lng: float, state: SafeZoneState) -> bool:
    if not state.enabled:
        return True
    return haversine_meters(lat, lng, state.center_lat, state.center_lng) <= state.current_radius_meters

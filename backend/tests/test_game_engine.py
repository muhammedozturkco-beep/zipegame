from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from backend.game.geo import has_self_intersection, haversine_meters, point_in_polygon, polygon_area_sq_meters
from backend.game.safe_zone import compute_safe_zone_state, is_inside_safe_zone
from backend.game.state_machine import InvalidStateTransitionError, assert_transition
from backend.game.visibility import can_viewer_see_target_location
from backend.models.enums import GameStatus, PlayerRole, PlayerStatus, TeamType


def test_haversine_and_polygon_validation() -> None:
    # ~111m per 0.001 deg latitude
    dist = haversine_meters(39.9000, 32.8600, 39.9010, 32.8600)
    assert 105.0 <= dist <= 115.0

    valid_ring = [
        [32.8560, 39.9000],
        [32.8660, 39.9000],
        [32.8660, 39.9070],
        [32.8560, 39.9070],
        [32.8560, 39.9000],
    ]
    assert not has_self_intersection(valid_ring)
    assert polygon_area_sq_meters(valid_ring) > 500_000
    assert point_in_polygon(39.9035, 32.8610, valid_ring)
    assert not point_in_polygon(39.9100, 32.8610, valid_ring)

    bowtie_ring = [
        [32.8560, 39.9000],
        [32.8660, 39.9070],
        [32.8660, 39.9000],
        [32.8560, 39.9070],
        [32.8560, 39.9000],
    ]
    assert has_self_intersection(bowtie_ring)


def test_game_state_machine_transitions() -> None:
    assert assert_transition(GameStatus.LOBBY, GameStatus.COUNTDOWN) == GameStatus.COUNTDOWN
    assert assert_transition(GameStatus.COUNTDOWN, GameStatus.HIDING) == GameStatus.HIDING
    assert assert_transition(GameStatus.HIDING, GameStatus.ACTIVE) == GameStatus.ACTIVE
    assert assert_transition(GameStatus.ACTIVE, GameStatus.FINISHED) == GameStatus.FINISHED

    with pytest.raises(InvalidStateTransitionError):
        assert_transition(GameStatus.FINISHED, GameStatus.ACTIVE)
    with pytest.raises(InvalidStateTransitionError):
        assert_transition(GameStatus.LOBBY, GameStatus.FINISHED)


def test_visibility_matrix_enforces_server_privacy() -> None:
    cfg = {
        "location": {
            "teammate_visibility": True,
            "hider_sees_seeker": True,
            "seeker_sees_hider": False,
            "spectator_sees_all": True,
            "spectator_sees_seekers": True,
            "spectator_sees_hiders": True,
        },
        "safe_zone": {
            "reveal_out_of_bounds_to_hunter": False,
        },
    }

    # Seeker CANNOT see active Hider
    allowed, _ = can_viewer_see_target_location(
        viewer_user_id=1,
        viewer_role=PlayerRole.SEEKER.value,
        viewer_team=TeamType.HUNTERS.value,
        target_user_id=2,
        target_role=PlayerRole.HIDER.value,
        target_team=TeamType.HIDERS.value,
        target_status=PlayerStatus.ACTIVE.value,
        game_status=GameStatus.ACTIVE.value,
        config_snapshot=cfg,
    )
    assert allowed is False

    # Hider CAN see teammate Hider and Seeker
    allowed_mate, _ = can_viewer_see_target_location(
        viewer_user_id=2,
        viewer_role=PlayerRole.HIDER.value,
        viewer_team=TeamType.HIDERS.value,
        target_user_id=3,
        target_role=PlayerRole.HIDER.value,
        target_team=TeamType.HIDERS.value,
        target_status=PlayerStatus.ACTIVE.value,
        game_status=GameStatus.ACTIVE.value,
        config_snapshot=cfg,
    )
    assert allowed_mate is True

    allowed_seeker, _ = can_viewer_see_target_location(
        viewer_user_id=2,
        viewer_role=PlayerRole.HIDER.value,
        viewer_team=TeamType.HIDERS.value,
        target_user_id=1,
        target_role=PlayerRole.SEEKER.value,
        target_team=TeamType.HUNTERS.value,
        target_status=PlayerStatus.ACTIVE.value,
        game_status=GameStatus.ACTIVE.value,
        config_snapshot=cfg,
    )
    assert allowed_seeker is True

    # Nobody sees Spectator location
    allowed_spec, _ = can_viewer_see_target_location(
        viewer_user_id=1,
        viewer_role=PlayerRole.SEEKER.value,
        viewer_team=TeamType.HUNTERS.value,
        target_user_id=4,
        target_role=PlayerRole.SPECTATOR.value,
        target_team=TeamType.NONE.value,
        target_status=PlayerStatus.SPECTATING.value,
        game_status=GameStatus.ACTIVE.value,
        config_snapshot=cfg,
    )
    assert allowed_spec is False


def test_deterministic_safe_zone_shrink() -> None:
    started = datetime.now(timezone.utc) - timedelta(minutes=15)
    cfg = {
        "general": {"game_duration_minutes": 20},
        "safe_zone": {
            "enabled": True,
            "start_after_percent": 50,
            "initial_radius_meters": 500.0,
            "final_radius_meters": 100.0,
            "shrink_interval_seconds": 60,
        },
    }
    state = compute_safe_zone_state(39.9035, 32.8610, started, 0, cfg)
    assert state.is_shrinking_active is True
    assert state.current_radius_meters < 500.0
    assert state.current_radius_meters >= 100.0
    assert is_inside_safe_zone(39.9035, 32.8610, state) is True
    assert is_inside_safe_zone(39.9500, 32.9000, state) is False

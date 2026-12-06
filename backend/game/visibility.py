from __future__ import annotations

from typing import Any

from backend.models.enums import GameStatus, PlayerRole, PlayerStatus


def can_viewer_see_target_location(
    viewer_user_id: int,
    viewer_role: str,
    viewer_team: str,
    target_user_id: int,
    target_role: str,
    target_team: str,
    target_status: str,
    game_status: str,
    config_snapshot: dict[str, Any],
    target_out_of_bounds: bool = False,
) -> tuple[bool, bool]:
    """
    Determine whether `viewer` can receive `target`'s coordinates and whether they must be coarsened.
    Returns (allowed, approximate_only).
    """
    if viewer_user_id == target_user_id:
        return True, False

    if target_status in (PlayerStatus.LEFT.value, PlayerStatus.KICKED.value):
        return False, False

    # Spectators never broadcast location
    if target_role == PlayerRole.SPECTATOR.value or target_status == PlayerStatus.SPECTATING.value:
        return False, False

    location_cfg = config_snapshot.get("location", {})
    safe_zone_cfg = config_snapshot.get("safe_zone", {})

    # Before hiding/active starts, do not leak opposing positions
    if game_status in (GameStatus.CREATED.value, GameStatus.LOBBY.value):
        if location_cfg.get("teammate_visibility", True) and viewer_role == target_role and viewer_team == target_team:
            return True, False
        return False, False

    # Viewer is Spectator
    if viewer_role == PlayerRole.SPECTATOR.value:
        if not location_cfg.get("spectator_sees_all", True):
            return False, False
        if target_role == PlayerRole.SEEKER.value:
            return bool(location_cfg.get("spectator_sees_seekers", True)), False
        if target_role == PlayerRole.HIDER.value:
            return bool(location_cfg.get("spectator_sees_hiders", True)), False
        return False, False

    # Viewer is Seeker / Hunter
    if viewer_role == PlayerRole.SEEKER.value:
        if target_role == PlayerRole.SEEKER.value:
            return True, False
        if target_role == PlayerRole.HIDER.value:
            if location_cfg.get("seeker_sees_hider", False):
                return True, False
            if target_out_of_bounds and safe_zone_cfg.get("reveal_out_of_bounds_to_hunter", False):
                return True, True
            return False, False

    # Viewer is Hider
    if viewer_role == PlayerRole.HIDER.value:
        if target_role == PlayerRole.HIDER.value:
            if location_cfg.get("teammate_visibility", True):
                return True, False
            return False, False
        if target_role == PlayerRole.SEEKER.value:
            return bool(location_cfg.get("hider_sees_seeker", True)), False

    return False, False

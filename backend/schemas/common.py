from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from backend.models.enums import AreaType, GameMode, GeometryType, PlayerRole, SystemRole, TeamType


class TelegramAuthRequest(BaseModel):
    init_data: str = Field(..., min_length=1)


class DevLoginRequest(BaseModel):
    telegram_id: int = Field(..., gt=0)
    display_name: str = Field(..., min_length=2, max_length=80)
    username: str | None = Field(default=None, max_length=64)


class AdminLoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class UserSummary(BaseModel):
    id: int
    telegram_id: int | None
    username: str | None
    display_name: str
    system_role: str
    status: str
    risk_score: float
    warning_count: int
    privacy_accepted_at: datetime | None
    created_at: datetime
    last_seen_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserSummary


class AreaCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)
    area_type: AreaType = AreaType.PLAY_ZONE
    geometry_type: GeometryType = GeometryType.POLYGON
    parent_area_id: int | None = None
    geometry_json: dict[str, Any]
    center_lat: float = Field(..., ge=-90, le=90)
    center_lng: float = Field(..., ge=-180, le=180)
    radius_meters: float | None = Field(default=None, ge=5, le=50000)
    is_active: bool = True
    allowed_modes: list[GameMode] = Field(default_factory=lambda: [GameMode.SOLO, GameMode.TEAM, GameMode.INFECTION])
    min_players: int = Field(default=2, ge=2, le=200)
    max_players: int = Field(default=50, ge=2, le=500)
    active_from_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    active_to_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")


class AreaUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    geometry_type: GeometryType | None = None
    geometry_json: dict[str, Any] | None = None
    center_lat: float | None = Field(default=None, ge=-90, le=90)
    center_lng: float | None = Field(default=None, ge=-180, le=180)
    radius_meters: float | None = Field(default=None, ge=5, le=50000)
    is_active: bool | None = None
    allowed_modes: list[GameMode] | None = None
    min_players: int | None = Field(default=None, ge=2, le=200)
    max_players: int | None = Field(default=None, ge=2, le=500)
    active_from_time: str | None = None
    active_to_time: str | None = None
    reason: str | None = None


class AreaResponse(BaseModel):
    id: int
    name: str
    description: str
    area_type: str
    geometry_type: str
    parent_area_id: int | None
    geometry_json: dict[str, Any]
    center_lat: float
    center_lng: float
    radius_meters: float | None
    is_active: bool
    allowed_modes: list[str]
    min_players: int
    max_players: int
    active_from_time: str | None
    active_to_time: str | None
    created_at: datetime
    updated_at: datetime


class RoomCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    area_id: int = Field(..., gt=0)
    config_id: int | None = Field(default=None, gt=0)
    game_mode: GameMode | None = None
    max_players: int | None = Field(default=None, ge=2, le=200)
    initial_lat: float | None = Field(default=None, ge=-90, le=90)
    initial_lng: float | None = Field(default=None, ge=-180, le=180)


class RoomJoinRequest(BaseModel):
    invite_token: str | None = None


class ReadyRequest(BaseModel):
    ready: bool = True


class TeamSelectRequest(BaseModel):
    team: TeamType


class CatchAttemptRequest(BaseModel):
    target_user_id: int = Field(..., gt=0)
    event_id: str | None = Field(default=None, max_length=64)


class PingSendRequest(BaseModel):
    message: str = Field(default="", max_length=200)
    template_index: int | None = None


class AdminActionReasonRequest(BaseModel):
    reason: str = Field(default="", max_length=500)


class AdminUserModerationRequest(BaseModel):
    action: str = Field(..., pattern="^(WARN|SUSPEND|BAN|UNBAN|ACTIVATE)$")
    reason: str = Field(..., min_length=3, max_length=500)
    duration_hours: int | None = Field(default=None, ge=1, le=8760)


class AdminRoleUpdateRequest(BaseModel):
    system_role: SystemRole
    reason: str = Field(..., min_length=3, max_length=500)


class AdminCreateOperatorRequest(BaseModel):
    admin_username: str = Field(..., min_length=3, max_length=64)
    display_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    system_role: SystemRole = SystemRole.MODERATOR


class GameConfigCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    slug: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$")
    description: str = Field(default="", max_length=500)
    settings_json: dict[str, Any]
    locked_fields_json: list[str] = Field(default_factory=list)
    is_default: bool = False


class GameConfigUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    settings_json: dict[str, Any]
    locked_fields_json: list[str] | None = None
    is_default: bool | None = None
    change_summary: str = Field(default="Ayarlar guncellendi", max_length=300)
    apply_to_active_game_id: str | None = None
    reason: str | None = None


class GameStartRequest(BaseModel):
    require_all_ready: bool = False
    seeker_user_ids: list[int] | None = None


class RoomPlayerView(BaseModel):
    user_id: int
    display_name: str
    username: str | None
    role: PlayerRole | str
    team: TeamType | str
    player_status: str
    marker_variant: str
    is_connected: bool
    joined_at: datetime
    ready_at: datetime | None
    caught_at: datetime | None
    catches_count: int
    checkpoints_reached: int
    last_seen_at: datetime
    # Notice: NO lat/lng fields here! Coordinates are strictly transmitted via visibility-filtered location events.

from __future__ import annotations

from enum import StrEnum


class SystemRole(StrEnum):
    SUPER_ADMIN = "SUPER_ADMIN"
    ADMIN = "ADMIN"
    MODERATOR = "MODERATOR"
    SUPPORT = "SUPPORT"
    PLAYER = "PLAYER"


ADMIN_ROLES = {
    SystemRole.SUPER_ADMIN,
    SystemRole.ADMIN,
    SystemRole.MODERATOR,
    SystemRole.SUPPORT,
}


class UserStatus(StrEnum):
    ACTIVE = "ACTIVE"
    WARNED = "WARNED"
    SUSPENDED = "SUSPENDED"
    BANNED = "BANNED"
    DELETED = "DELETED"


class GameStatus(StrEnum):
    CREATED = "CREATED"
    LOBBY = "LOBBY"
    COUNTDOWN = "COUNTDOWN"
    HIDING = "HIDING"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    FINISHED = "FINISHED"
    CANCELLED = "CANCELLED"
    ABORTED = "ABORTED"


LIVE_GAME_STATUSES = {
    GameStatus.COUNTDOWN,
    GameStatus.HIDING,
    GameStatus.ACTIVE,
    GameStatus.PAUSED,
}

TERMINAL_GAME_STATUSES = {
    GameStatus.FINISHED,
    GameStatus.CANCELLED,
    GameStatus.ABORTED,
}


class GameMode(StrEnum):
    SOLO = "SOLO"
    TEAM = "TEAM"
    INFECTION = "INFECTION"


class PlayerRole(StrEnum):
    SEEKER = "SEEKER"
    HIDER = "HIDER"
    SPECTATOR = "SPECTATOR"


class TeamType(StrEnum):
    NONE = "NONE"
    HUNTERS = "HUNTERS"
    HIDERS = "HIDERS"


class PlayerStatus(StrEnum):
    WAITING = "WAITING"
    READY = "READY"
    ACTIVE = "ACTIVE"
    CAUGHT = "CAUGHT"
    ELIMINATED = "ELIMINATED"
    SPECTATING = "SPECTATING"
    LEFT = "LEFT"
    KICKED = "KICKED"


class AreaType(StrEnum):
    PLAY_ZONE = "PLAY_ZONE"
    NO_GO_ZONE = "NO_GO_ZONE"
    SAFE_ZONE = "SAFE_ZONE"
    CHECKPOINT = "CHECKPOINT"
    SPAWN_POINT = "SPAWN_POINT"


class GeometryType(StrEnum):
    POLYGON = "POLYGON"
    CIRCLE = "CIRCLE"
    POINT = "POINT"

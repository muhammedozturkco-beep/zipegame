from __future__ import annotations

from backend.models.enums import GameStatus


class InvalidStateTransitionError(ValueError):
    """Raised when an invalid game state transition is attempted."""


VALID_TRANSITIONS: dict[GameStatus, set[GameStatus]] = {
    GameStatus.CREATED: {GameStatus.LOBBY, GameStatus.CANCELLED},
    GameStatus.LOBBY: {GameStatus.COUNTDOWN, GameStatus.CANCELLED, GameStatus.ABORTED},
    GameStatus.COUNTDOWN: {
        GameStatus.HIDING,
        GameStatus.ACTIVE,
        GameStatus.PAUSED,
        GameStatus.CANCELLED,
        GameStatus.ABORTED,
    },
    GameStatus.HIDING: {
        GameStatus.ACTIVE,
        GameStatus.PAUSED,
        GameStatus.FINISHED,
        GameStatus.ABORTED,
    },
    GameStatus.ACTIVE: {
        GameStatus.PAUSED,
        GameStatus.FINISHED,
        GameStatus.ABORTED,
    },
    GameStatus.PAUSED: {
        GameStatus.HIDING,
        GameStatus.ACTIVE,
        GameStatus.FINISHED,
        GameStatus.ABORTED,
    },
    GameStatus.FINISHED: set(),
    GameStatus.CANCELLED: set(),
    GameStatus.ABORTED: set(),
}


def can_transition(current: GameStatus | str, target: GameStatus | str) -> bool:
    cur = GameStatus(current)
    tgt = GameStatus(target)
    return tgt in VALID_TRANSITIONS.get(cur, set())


def assert_transition(current: GameStatus | str, target: GameStatus | str) -> GameStatus:
    cur = GameStatus(current)
    tgt = GameStatus(target)
    if not can_transition(cur, tgt):
        raise InvalidStateTransitionError(f"Invalid state transition: {cur.value} -> {tgt.value}")
    return tgt

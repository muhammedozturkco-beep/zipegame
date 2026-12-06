from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.db import Base
from backend.models.enums import GameMode, GameStatus, PlayerRole, PlayerStatus, TeamType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    area_id: Mapped[int] = mapped_column(ForeignKey("game_areas.id"), nullable=False)
    config_id: Mapped[int] = mapped_column(ForeignKey("game_configs.id"), nullable=False)
    game_mode: Mapped[str] = mapped_column(String(32), default=GameMode.SOLO.value, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=GameStatus.LOBBY.value, nullable=False, index=True)
    invite_token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    telegram_chat_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_players: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    admin_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RoomPlayer(Base):
    __tablename__ = "room_players"
    __table_args__ = (UniqueConstraint("room_id", "user_id", name="uq_room_player"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_id: Mapped[str] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(32), default=PlayerRole.HIDER.value, nullable=False)
    team: Mapped[str] = mapped_column(String(32), default=TeamType.NONE.value, nullable=False)
    player_status: Mapped[str] = mapped_column(String(32), default=PlayerStatus.WAITING.value, nullable=False)
    marker_variant: Mapped[str] = mapped_column(String(32), nullable=False)
    is_connected: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    caught_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    caught_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    catches_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    checkpoints_reached: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

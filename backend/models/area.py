from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.db import Base
from backend.models.enums import AreaType, GeometryType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class GameArea(Base):
    __tablename__ = "game_areas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    area_type: Mapped[str] = mapped_column(String(32), default=AreaType.PLAY_ZONE.value, nullable=False)
    geometry_type: Mapped[str] = mapped_column(String(32), default=GeometryType.POLYGON.value, nullable=False)
    parent_area_id: Mapped[int | None] = mapped_column(ForeignKey("game_areas.id", ondelete="CASCADE"), nullable=True)

    # GeoJSON-style geometry: {"type": "Polygon", "coordinates": [[[lng, lat], ...]]} or {"type": "Circle", ...}
    geometry_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    center_lat: Mapped[float] = mapped_column(Float, nullable=False)
    center_lng: Mapped[float] = mapped_column(Float, nullable=False)
    radius_meters: Mapped[float | None] = mapped_column(Float, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allowed_modes: Mapped[list] = mapped_column(JSON, default=lambda: ["SOLO", "TEAM", "INFECTION"], nullable=False)
    min_players: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    max_players: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    active_from_time: Mapped[str | None] = mapped_column(String(8), nullable=True)  # HH:MM
    active_to_time: Mapped[str | None] = mapped_column(String(8), nullable=True)    # HH:MM

    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

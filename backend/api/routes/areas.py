from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.rbac import get_current_user
from backend.db import get_db
from backend.models.area import GameArea
from backend.models.enums import AreaType
from backend.models.game_config import GameConfig
from backend.models.user import User

router = APIRouter(tags=["Areas & Configs"])


@router.get("/api/areas")
async def list_available_areas(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(
        select(GameArea)
        .where(GameArea.area_type == AreaType.PLAY_ZONE.value, GameArea.is_active.is_(True))
        .order_by(GameArea.id.asc())
    )
    areas = list(res.scalars().all())
    return {
        "areas": [
            {
                "id": a.id,
                "name": a.name,
                "description": a.description,
                "area_type": a.area_type,
                "geometry_type": a.geometry_type,
                "geometry_json": a.geometry_json,
                "center_lat": a.center_lat,
                "center_lng": a.center_lng,
                "radius_meters": a.radius_meters,
                "is_active": a.is_active,
                "allowed_modes": a.allowed_modes,
                "min_players": a.min_players,
                "max_players": a.max_players,
                "active_from_time": a.active_from_time,
                "active_to_time": a.active_to_time,
            }
            for a in areas
        ]
    }


@router.get("/api/configs")
async def list_public_configs(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = await db.execute(select(GameConfig).where(GameConfig.is_active.is_(True)).order_by(GameConfig.id.asc()))
    configs = list(res.scalars().all())
    return {
        "configs": [
            {
                "id": c.id,
                "name": c.name,
                "slug": c.slug,
                "description": c.description,
                "version": c.version,
                "is_default": c.is_default,
                "settings_json": c.settings_json,
                "locked_fields_json": c.locked_fields_json,
            }
            for c in configs
        ]
    }

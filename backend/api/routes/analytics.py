from __future__ import annotations

import csv
import io
from collections import Counter

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.rbac import require_permission
from backend.db import get_db
from backend.models.game import Game, GameEvent
from backend.models.user import User

router = APIRouter(prefix="/api/admin", tags=["Analytics"])


@router.get("/analytics")
async def get_analytics_summary(
    _admin: User = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    games = list((await db.execute(select(Game).order_by(Game.started_at.desc()).limit(500))).scalars().all())
    events = list((await db.execute(select(GameEvent).order_by(GameEvent.created_at.desc()).limit(1000))).scalars().all())

    mode_counts = Counter(g.game_mode for g in games)
    status_counts = Counter(g.status for g in games)
    finish_reasons = Counter(g.finish_reason for g in games if g.finish_reason)
    event_counts = Counter(e.event_type for e in events)

    return {
        "total_games_sampled": len(games),
        "by_mode": dict(mode_counts),
        "by_status": dict(status_counts),
        "by_finish_reason": dict(finish_reasons),
        "event_breakdown": dict(event_counts),
    }


@router.get("/analytics/export.csv")
async def export_games_csv(
    _admin: User = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
) -> Response:
    games = list((await db.execute(select(Game).order_by(Game.started_at.desc()).limit(500))).scalars().all())
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["game_id", "room_id", "mode", "status", "config_version", "started_at", "finished_at", "winner_team", "finish_reason"])
    for g in games:
        writer.writerow([
            g.id,
            g.room_id,
            g.game_mode,
            g.status,
            g.config_version,
            g.started_at.isoformat(),
            g.finished_at.isoformat() if g.finished_at else "",
            g.winner_team or "",
            g.finish_reason or "",
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=zipe-games-report.csv"},
    )

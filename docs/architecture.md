# Zipe Game - Technical Architecture

## Overview
Zipe Game uses a unified Python 3.13 backend paired with two independently bundled TypeScript/Vite frontend applications:
1. **Backend (`backend/`)**: FastAPI REST API, WebSocket real-time gateway, authoritative game engine, background phase/Safe Zone scheduler, and `aiogram v3` Telegram Bot worker.
2. **Player Mini App (`webapp/`)**: Mobile-first dark-themed Telegram WebApp featuring Leaflet maps, custom geometric+coded SVG `marker_variant` markers, draggable bottom sheets, Geolocation `watchPosition`, Screen Wake Lock, and WebSocket reconnection.
3. **Administration Panel (`admin/`)**: Separate RBAC-protected operations center with responsive desktop sidebar / mobile drawer, interactive Leaflet polygon & circle area editor, versioned GameConfig center, live game monitoring, and audit logging.

## Service Components
- **API & Auth (`backend/api/`, `backend/auth/`)**: Validates Telegram `initData` via HMAC-SHA256, issues short-lived player or admin JWTs, enforces RBAC permissions on every endpoint, and logs sensitive admin mutations to `admin_audit_logs`.
- **Game Engine (`backend/game/`)**:
  - `state_machine.py`: Enforces deterministic transitions (`CREATED -> LOBBY -> COUNTDOWN -> HIDING -> ACTIVE -> FINISHED`, plus `PAUSED`, `CANCELLED`, `ABORTED`).
  - `visibility.py`: Server-side per-recipient location filter matrix (`SEEKER`, `HIDER`, `SPECTATOR`, `ADMIN`).
  - `capture.py`: Server-side Haversine range check, freshness check, accuracy threshold, atomic catch lock, infection/spectator transition, and priority-ordered win resolution.
  - `safe_zone.py` & `checkpoints.py`: Deterministic time-based Safe Zone shrinking and scheduled Checkpoint cycles.
- **Ephemeral State (`backend/redis_store.py`)**: Stores TTL-bound live coordinates, ping broadcasts, rate limits, and distributed catch locks in Redis (or `memory://` in local dev/test).
- **Persistence (`backend/models/`, `migrations/`)**: PostgreSQL (`asyncpg`) via SQLAlchemy 2 + Alembic.

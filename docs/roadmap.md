# Zipe Game - Development Roadmap & Requirements Checklist

## Technical Stack & Architecture Decisions
- **Backend Stack:** Python 3.13, FastAPI, Uvicorn, WebSockets, aiogram v3, SQLAlchemy 2 (async), Alembic, Pydantic v2.
- **Persistence & Ephemeral State:** PostgreSQL (`asyncpg`) for durable data; Redis (`redis.asyncio`) for ephemeral live coordinates (TTL), pub/sub room channels, rate limiting, and atomic capture locks. Local test/dev environments support `sqlite+aiosqlite` and an in-memory Redis-compatible adapter (`memory://`) without altering domain logic.
- **Frontends (Separately Bundled):**
  - `webapp/`: Player Telegram Mini App (TypeScript, Vite, Leaflet.js, Lucide SVG icons, CSS design tokens).
  - `admin/`: Separate Administration Panel (TypeScript, Vite, Leaflet.js + interactive polygon/circle editor, Lucide SVG icons, desktop sidebar + mobile bottom nav/drawer).
- **Strict Rules:**
  - Zero emojis anywhere in UI, bot messages, logs, tests, or documentation (enforced by automated test).
  - All icons rendered via Lucide SVG or custom SVG.
  - Server-authoritative game state, capture validation, Haversine math, and per-recipient location visibility filtering.
  - `DEBUG_MODE` and Mock GPS strictly blocked when `APP_ENV=production`.

---

## Master Requirements Checklist

### Phase 1: Architecture, Backend Foundation, Database, Auth, Bot & RBAC
- [x] Structured development roadmap & architecture docs
- [x] Repo layout (`backend/`, `webapp/`, `admin/`, `migrations/`, `docs/`)
- [x] `.env.example`, `requirements.txt`, `pyproject.toml`, `alembic.ini`, `Dockerfile`, `docker-compose.yml`
- [x] Core settings & strict production validation (`config.py`)
- [x] SQLAlchemy 2 async models (`User`, `Room`, `RoomPlayer`, `Game`, `GameConfig`, `GameConfigVersion`, `GameArea`, `PlayerLocation`, `GameEvent`, `AdminAuditLog`, `AbuseReport`, `DataExportRequest`, `SystemSetting`, `NotificationTemplate`)
- [x] Alembic migrations + initial seed profiles (`Hizli Oyun`, `Klasik Saklambac`, `Uzun Oyun`, `Takimli Mucadele`, `Enfeksiyon`, `Test Profili`)
- [x] Telegram `initData` HMAC-SHA256 verification + `auth_date` expiry + short-lived JWT access tokens
- [x] RBAC (`Super Admin`, `Admin`, `Moderator`, `Support`, `Player`) + server-side dependencies + audit logging
- [x] Telegram Bot (`aiogram v3`) with `/start`, `/zipekur`, `/durum`, `/katil`, `/kurallar`, `/yardim` + group announcements
- [x] Phase 1 REST APIs & unit/integration tests

### Phase 2: Player Mini App, Design System, Interactive Map & Lobby
- [x] Mobile-first dark high-contrast design system (zero emojis, Lucide SVG, safe-area insets)
- [x] Centralized i18n (`tr` default, extensible structure)
- [x] Telegram Mini App SDK wrapper + authorized dev login fallback
- [x] Screens: Splash/Auth, Home, Room Lobby, Pre-Game Permission Gate, Live Game Map, Spectator View, Results View
- [x] Offline / Error / Empty / Loading / Denied Permission complete states
- [x] Leaflet map with area boundary, safe zone, checkpoints, custom SVG `marker_variant` markers + staleness states
- [x] Draggable bottom sheet (`Tumu`, `Takimim`, `Yakalananlar`, `Olaylar`) & one-hand bottom action dock

### Phase 3: Real-Time GPS, WebSocket Infrastructure, Room Management & Visibility
- [x] WebSocket gateway with JWT auth, heartbeat, sequence numbers, idempotent `event_id`, rate limiting
- [x] Client WebSocket manager with exponential backoff & snapshot resync
- [x] Geolocation `watchPosition` manager, Screen Wake Lock, Page Visibility handling
- [x] Server-side location ingestion validation (bounds, accuracy, speed jump risk scoring, staleness, TTL)
- [x] Per-recipient location visibility matrix enforcement (`Hunter`, `Hider`, `Spectator`, `Admin`)
- [x] Room lifecycle & invite code validation (only inside active `GameArea`)

### Phase 4: Complete Game Engine
- [x] Deterministic state machine (`CREATED -> LOBBY -> COUNTDOWN -> HIDING -> ACTIVE -> FINISHED`, plus `PAUSED`, `CANCELLED`, `ABORTED`)
- [x] Immutable `GameConfig` snapshot per game + explicit admin "apply to active game" audit workflow
- [x] Solo mode (seekers locked during hiding phase, hiders hidden from seekers, seekers visible per config)
- [x] Team mode (Hunters vs Hiders, auto/manual balance validation)
- [x] Infection mode (atomic role conversion, single broadcast event, double-catch lock)
- [x] Spectator mode (GPS broadcast stopped, role-filtered visibility, text/SVG-icon reactions, action blocks)
- [x] Haversine capture validation + atomic catch lock + idempotency
- [x] Deterministic Safe Zone shrinking scheduler + out-of-bounds warning/penalty
- [x] Dynamic Checkpoints activation, radius check, reward/effect, reuse limits
- [x] Ephemeral Ping / Signal system (approx radius default, cooldowns, room caps, spam limit)
- [x] Multi-condition game finish resolver with priority ordering

### Phase 5: Administration Panel, Map Editor & Configuration Center
- [x] Separate `admin/` app with dedicated auth + RBAC enforcement
- [x] Responsive layout: desktop fixed sidebar + top bar; mobile bottom nav + drawer + card lists
- [x] All 14 Panel sections implemented (Overview, Live Games, Map & Areas, Game Modes, Game Rules, Players, Rooms & Invites, Notifications, Analytics & Reports, Security & Moderation, System Health, Admins & Permissions, General Settings, Audit Logs)
- [x] Interactive Map Area Editor (draw/drag/edit vertices polygons, circles, no-go zones, checkpoints, spawn points, self-intersection validation, overlap checks)
- [x] Game Config Center with version history, diff summary, min/max validation, revert, active-game impact confirmation modal
- [x] Live Game Monitoring (pause/resume/finish, kick/spectate player, admin notes, audited full-coordinate access)
- [x] Dangerous action confirmation dialogs + reason capture + audit log

### Phase 6: Testing, Security Audits, Performance Optimization & Deployment Docs
- [x] Mock GPS simulation controls (route playback, map-click virtual GPS, packet loss/disconnect toggle)
- [x] Full unit, integration, RBAC authorization, anti-cheat, zero-emoji, and WebSocket visibility tests
- [x] KVKK data retention & user export/anonymize workflow
- [x] Load/performance benchmark script & measured results report (`docs/performance-report.md`)
- [x] Complete documentation (`architecture.md`, `api-events.md`, `security.md`, `deployment.md`, `README.md`)

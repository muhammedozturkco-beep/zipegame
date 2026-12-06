# Zipe Game - REST API & WebSocket Event Contracts

## REST Endpoints (OpenAPI available at `/docs`)

### Auth & Profile
- `POST /api/auth/telegram` - Validate Telegram WebApp `initData` HMAC-SHA256 and issue player JWT.
- `POST /api/auth/dev-login` - Development-only test player login (blocked when `APP_ENV=production` or `DEBUG_MODE=false`).
- `POST /api/auth/admin/login` - Admin panel credential login, issues `admin`-scoped JWT, writes `ADMIN_LOGIN` audit entry.
- `GET /api/me` - Current user profile, recent rooms, and client map/debug configuration.
- `POST /api/me/privacy` - Record KVKK privacy acceptance timestamp.
- `POST /api/me/data-request` - Submit `EXPORT` or `DELETE` personal data request.

### Areas, Configs, Rooms & Games
- `GET /api/areas` - List active `PLAY_ZONE` areas.
- `GET /api/configs` - List active `GameConfig` profiles.
- `POST /api/rooms` - Create a room inside an active `GameArea`.
- `POST /api/rooms/code/{code}/join` - Join a room by 8-char code and optional invite token.
- `GET /api/rooms/{id}` - Get visibility-filtered room snapshot (roster DTO never includes raw coordinates).
- `POST /api/rooms/{id}/ready` - Toggle player ready state in `LOBBY`.
- `POST /api/rooms/{id}/team` - Select `HUNTERS` or `HIDERS` team in `LOBBY`.
- `POST /api/rooms/{id}/start` - Owner starts the game, creating an immutable `GameConfig` snapshot.
- `POST /api/games/{id}/pause`, `/resume`, `/finish`, `/catch` - Owner game controls and server-verified catch endpoint.

### Administration (`/api/admin/*`, RBAC-enforced)
- `GET /api/admin/dashboard` - Live operational KPIs.
- `GET /api/admin/games`, `GET /api/admin/games/{id}/snapshot`, `POST /api/admin/games/{id}/pause|resume|finish`.
- `GET/POST/PUT/DELETE /api/admin/areas` - Area CRUD with self-intersection and overlap checks.
- `GET/POST/PUT /api/admin/game-configs`, `GET /api/admin/game-configs/{id}/versions`.
- `GET /api/admin/users`, `POST /api/admin/users/{id}/moderate`, `GET /api/admin/users/{id}/export`, `POST /api/admin/users/{id}/anonymize`.
- `GET /api/admin/rooms`, `POST /api/admin/rooms/{id}/close`.
- `GET/PUT /api/admin/notifications`, `GET /api/admin/analytics`, `GET /api/admin/analytics/export.csv`.
- `GET /api/admin/security`, `POST /api/admin/security/reports/{id}/resolve`.
- `GET /api/admin/health`, `GET/POST /api/admin/operators`, `PUT /api/admin/operators/{id}/role`, `GET/PUT /api/admin/settings`, `GET /api/admin/audit-logs`.

## WebSocket Endpoint
`WS /ws/rooms/{room_id}?token=<JWT>&admin_exact=false`

All messages use an envelope with `type`, `event_id`, `room_id`, `server_timestamp`, `sequence`, and `data`.

### Client -> Server
- `ping`
- `location:update` (`lat`, `lng`, `accuracy`, `heading`, `speed`, `client_timestamp`)
- `location:mock_update` (allowed only when `DEBUG_MODE=true` and `APP_ENV != production`)
- `player:ready`, `player:team_select`
- `game:catch_attempt` (`target_user_id`, `event_id`)
- `game:ping` (`message`)
- `chat:send` (`message`, `reaction_icon`)

### Server -> Client
- `room:state`, `player:joined`, `player:left`, `player:ready_changed`, `player:team_changed`, `player:role_changed`
- `player:location` (strictly filtered per recipient!)
- `game:countdown`, `game:hiding_started`, `game:started`, `game:paused`, `game:resumed`, `game:caught`, `game:safe_zone_updated`, `game:checkpoint_updated`, `game:checkpoint_claimed`, `game:ping`, `game:finished`
- `chat:message`, `system:warning`, `system:error`

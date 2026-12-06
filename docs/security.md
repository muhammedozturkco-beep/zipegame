# Zipe Game - Security, Privacy & Anti-Cheat Architecture

## 1. Telegram Authentication
- Mini App `initData` is verified server-side using HMAC-SHA256 with `WebAppData` key derivation against `TELEGRAM_BOT_TOKEN`.
- Keys are sorted lexicographically, `hash` is separated cleanly, and `auth_date` age is bounded by `TELEGRAM_INIT_DATA_MAX_AGE_SECONDS`.
- Upon verification, the server issues short-lived HS256 JWTs (`scope=player` or `scope=admin`).

## 2. Server-Authoritative Location Privacy
- Client-side hiding of hidden player coordinates is never relied upon.
- Roster endpoints (`RoomPlayerView`) omit `lat`/`lng` completely.
- `backend/game/visibility.py` evaluates every target location against the viewer's role, team, game phase, and `config_snapshot` before emitting `player:location` frames.
- Ping signals default to randomized offset circles (`approximate_radius_meters`) unless `exact_location=true` is explicitly enabled by an admin.
- Spectators never publish GPS coordinates.

## 3. KVKK & Data Retention
- Live coordinates are stored in Redis with TTL (`LOCATION_TTL_SECONDS`) and purged automatically when games finish (`delete_locations_after_game`).
- Raw coordinates are never written to application logs.
- Users can submit `EXPORT` and `DELETE` requests via `/api/me/data-request`; admins can export JSON packages and anonymize deleted accounts (`KVKK_USER_ANONYMIZE`).

## 4. Anti-Cheat Signals
- Incoming GPS updates check coordinate finiteness/range, timestamp drift, extreme low accuracy, and impossible speed jumps (> 40 m/s over > 80m).
- Suspicious jumps are rejected from live state and increment the user's `risk_score` for human moderator review instead of error-prone auto-bans.
- Capture requests verify room membership, active status, freshness, accuracy, Haversine distance, attempt cooldown, and an atomic per-target distributed lock.
- Mock GPS (`location:mock_update` and `/api/auth/dev-login`) is strictly rejected in production (`APP_ENV=production` or `DEBUG_MODE=false`).

## 5. RBAC & Audit Logging
- Admin endpoints require `scope=admin` JWTs and granular permissions (`SUPER_ADMIN`, `ADMIN`, `MODERATOR`, `SUPPORT`).
- Sensitive actions (admin login, viewing exact live coordinates, pausing/finishing games, area/config mutations, user bans, KVKK actions) write immutable records to `admin_audit_logs` with hashed IP metadata.

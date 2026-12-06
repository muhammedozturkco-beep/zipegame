# Zipe Game - Setup, Local Development & Production Deployment

## 1. Environment Variables
Copy `.env.example` to `.env` and configure:
- `APP_ENV=production`
- `DEBUG_MODE=false` (enforced by Pydantic validator in production)
- `APP_SECRET_KEY` and `ACCESS_TOKEN_SECRET`: distinct >= 32-char random secrets
- `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `TELEGRAM_WEBAPP_URL`
- `DATABASE_URL`: `postgresql+asyncpg://...`
- `REDIS_URL`: `redis://...`
- `ADMIN_BOOTSTRAP_USERNAME` and `ADMIN_BOOTSTRAP_PASSWORD`

## 2. Local Development
1. Start PostgreSQL & Redis (or use `docker compose up -d postgres redis`).
2. Create Python venv and install dependencies:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Run database migrations:
   ```bash
   alembic upgrade head
   ```
4. Start Backend API:
   ```bash
   uvicorn backend.main:app --reload --port 8000
   ```
5. Start Telegram Bot worker (when `TELEGRAM_BOT_TOKEN` is configured):
   ```bash
   python -m backend.bot.runner
   ```
6. Start Frontends:
   ```bash
   cd webapp && npm install && npm run dev
   cd admin && npm install && npm run dev
   ```

## 3. HTTPS Tunneling for Telegram Mini App & Mobile Geolocation
Browser `navigator.geolocation` and `navigator.wakeLock` require a secure HTTPS context (`https://`):
- Use Cloudflare Tunnel (`cloudflared tunnel --url http://localhost:5173`) or ngrok during local mobile testing.
- Set `TELEGRAM_WEBAPP_URL` to the HTTPS tunnel URL and register commands with `@BotFather` (`/setcommands`).

## 4. Production Deployment Checklist
- Terminate TLS at reverse proxy (Nginx / Caddy / Cloudflare) forwarding `/api` and `/ws` to Uvicorn/Gunicorn workers and serving `webapp/dist` at `/app` and `admin/dist` at `/admin`.
- Restrict Redis access to private network / password auth.
- Schedule automated PostgreSQL backups (`pg_dump`) and test restore procedures.
- Configure log rotation and monitor `/api/health` and `/api/admin/health`.
- Run `alembic upgrade head` prior to rolling out new container images; maintain database backup for rollback.

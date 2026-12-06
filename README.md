# Zipe Game

Real-time multiplayer location-based hide-and-seek and pursuit game platform for Telegram Bot, Telegram Mini App, and a dedicated Administration Panel.

## Project Structure

- `backend/` - FastAPI REST API, WebSocket realtime gateway, game engine, Telegram Bot (`aiogram v3`), SQLAlchemy 2 models, and tests.
- `webapp/` - Player Telegram Mini App (TypeScript, Vite, Leaflet.js, Lucide SVG icons).
- `admin/` - Standalone responsive Administration Panel and Map Area Editor (TypeScript, Vite, Leaflet.js).
- `migrations/` - Alembic database migrations.
- `docs/` - Architecture, API/WebSocket event contracts, security/KVKK, roadmap, and deployment documentation.

## Quick Start (Local Development)

1. Copy `.env.example` to `.env` and adjust values as needed.
2. Create a Python virtual environment and install backend dependencies:
   ```bash
   python -m venv .venv
   pip install -r requirements.txt
   ```
3. Run database migrations:
   ```bash
   alembic upgrade head
   ```
4. Install frontend dependencies:
   ```bash
   cd webapp && npm install
   cd ../admin && npm install
   ```
5. Start the backend server:
   ```bash
   uvicorn backend.main:app --reload --port 8000
   ```
6. Start the Player Mini App (`http://localhost:5173`) and Admin Panel (`http://localhost:5174`):
   ```bash
   cd webapp && npm run dev
   cd admin && npm run dev
   ```

See `docs/deployment.md` for Docker Compose, HTTPS tunneling (required for Geolocation/WakeLock on mobile), BotFather setup, and production deployment.

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    debug_mode: bool = True
    app_secret_key: str = "dev_secret_key_change_in_production_32chars"
    app_base_url: str = "http://localhost:8000"

    telegram_bot_token: str = "replace_me"
    telegram_bot_username: str = "zipe_game_bot"
    telegram_webapp_url: str = "http://localhost:5173"
    telegram_init_data_max_age_seconds: int = 300

    database_url: str = "sqlite+aiosqlite:///./zipe_dev.db"
    redis_url: str = "memory://"

    access_token_secret: str = "dev_jwt_secret_change_in_production_32chars"
    access_token_expire_minutes: int = 15
    admin_access_token_expire_minutes: int = 60

    allowed_origins: str = "http://localhost:5173,http://localhost:5174,http://127.0.0.1:5173,http://127.0.0.1:5174"

    location_ttl_seconds: int = 30
    location_max_accuracy_meters: float = 80.0
    location_min_interval_seconds: float = 2.0

    admin_bootstrap_username: str = "superadmin"
    admin_bootstrap_password: str = "ChangeMeAdmin123!"

    map_tile_url: str = "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
    map_tile_attribution: str = "OpenStreetMap contributors, CARTO"

    log_level: str = "INFO"
    run_bot_in_api: bool = False

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        if v.startswith("postgres://"):
            return "postgresql+asyncpg://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            return "postgresql+asyncpg://" + v[len("postgresql://"):]
        return v

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, v: str) -> str:
        return v.upper()

    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        if self.app_env == "production":
            if self.debug_mode:
                raise ValueError("DEBUG_MODE cannot be enabled when APP_ENV=production")
            if self.app_secret_key.startswith("replace_me") or self.app_secret_key.startswith("dev_") or len(self.app_secret_key) < 32:
                raise ValueError("APP_SECRET_KEY must be a strong secret (>= 32 chars) in production")
            if self.access_token_secret.startswith("replace_me") or self.access_token_secret.startswith("dev_") or len(self.access_token_secret) < 32:
                raise ValueError("ACCESS_TOKEN_SECRET must be a strong secret (>= 32 chars) in production")
            if self.database_url.startswith("sqlite"):
                raise ValueError("Production requires PostgreSQL DATABASE_URL")
            if self.redis_url.startswith("memory://"):
                raise ValueError("Production requires Redis REDIS_URL")
        return self

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_mock_gps_allowed(self) -> bool:
        return self.debug_mode and self.app_env in ("development", "test")


@lru_cache
def get_settings() -> Settings:
    return Settings()

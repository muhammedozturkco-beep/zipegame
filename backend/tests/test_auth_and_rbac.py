from __future__ import annotations

import time

import pytest
from httpx import AsyncClient

from backend.auth.telegram import TelegramAuthError, build_signed_init_data, verify_telegram_init_data
from backend.config import Settings, get_settings


def test_telegram_init_data_hmac_valid_and_tampered() -> None:
    token = "123456:TEST_BOT_TOKEN_FOR_HMAC"
    init_data = build_signed_init_data(
        telegram_id=900100,
        first_name="Ahmet",
        last_name="Yilmaz",
        username="ahmety",
        bot_token=token,
    )
    parsed = verify_telegram_init_data(init_data, bot_token=token, max_age_seconds=300)
    assert parsed.telegram_id == 900100
    assert parsed.display_name == "Ahmet Yilmaz"

    # Tampered hash must fail
    tampered = init_data[:-4] + "0000"
    with pytest.raises(TelegramAuthError):
        verify_telegram_init_data(tampered, bot_token=token)

    # Expired auth_date must fail
    old_data = build_signed_init_data(
        telegram_id=900100,
        first_name="Ahmet",
        bot_token=token,
        auth_date=int(time.time()) - 1000,
    )
    with pytest.raises(TelegramAuthError):
        verify_telegram_init_data(old_data, bot_token=token, max_age_seconds=300)


def test_production_safety_blocks_debug_mode() -> None:
    with pytest.raises(ValueError, match="DEBUG_MODE"):
        Settings(
            app_env="production",
            debug_mode=True,
            app_secret_key="a" * 40,
            access_token_secret="b" * 40,
            database_url="postgresql+asyncpg://u:p@localhost/db",
            redis_url="redis://localhost:6379/0",
        )


@pytest.mark.asyncio
async def test_telegram_auth_endpoint_and_rbac(client: AsyncClient) -> None:
    settings = get_settings()
    init_data = build_signed_init_data(
        telegram_id=777111,
        first_name="Deniz",
        username="deniz",
        bot_token=settings.telegram_bot_token,
    )
    resp = await client.post("/api/auth/telegram", json={"init_data": init_data})
    assert resp.status_code == 200
    player_token = resp.json()["access_token"]

    # Player must NOT access admin endpoints
    admin_attempt = await client.get(
        "/api/admin/dashboard",
        headers={"Authorization": f"Bearer {player_token}"},
    )
    assert admin_attempt.status_code in (401, 403)

    # Admin login succeeds and gets admin-scoped token
    admin_resp = await client.post(
        "/api/auth/admin/login",
        json={
            "username": settings.admin_bootstrap_username,
            "password": settings.admin_bootstrap_password,
        },
    )
    assert admin_resp.status_code == 200
    admin_token = admin_resp.json()["access_token"]

    dash = await client.get(
        "/api/admin/dashboard",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert dash.status_code == 200
    assert "metrics" in dash.json()
    assert dash.json()["metrics"]["total_users"] >= 2

    # Audit log must have recorded ADMIN_LOGIN
    audits = await client.get(
        "/api/admin/audit-logs",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert audits.status_code == 200
    assert any(log["action"] == "ADMIN_LOGIN" for log in audits.json()["logs"])

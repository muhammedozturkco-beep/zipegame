from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode


class TelegramAuthError(ValueError):
    """Raised when Telegram initData validation fails."""


@dataclass(frozen=True)
class TelegramUserPayload:
    telegram_id: int
    username: str | None
    first_name: str
    last_name: str | None
    language_code: str | None
    auth_date: int

    @property
    def display_name(self) -> str:
        parts = [p for p in (self.first_name, self.last_name) if p]
        return " ".join(parts).strip() or self.username or f"Player {self.telegram_id}"


def verify_telegram_init_data(
    init_data: str,
    bot_token: str,
    max_age_seconds: int = 300,
    now_ts: float | None = None,
) -> TelegramUserPayload:
    """Validate Telegram Mini App initData using HMAC-SHA256 per Telegram WebApp spec."""
    if not init_data or not init_data.strip():
        raise TelegramAuthError("Missing initData")
    if not bot_token or bot_token == "replace_me":
        raise TelegramAuthError("Telegram bot token is not configured")

    pairs = parse_qsl(init_data, keep_blank_values=True)
    data_map: dict[str, str] = {}
    received_hash: str | None = None

    for key, value in pairs:
        if key == "hash":
            received_hash = value
        else:
            data_map[key] = value

    if not received_hash:
        raise TelegramAuthError("Missing hash in initData")

    data_check_string = "\n".join(f"{k}={data_map[k]}" for k in sorted(data_map.keys()))

    secret_key = hmac.new(
        key=b"WebAppData",
        msg=bot_token.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).digest()

    calculated_hash = hmac.new(
        key=secret_key,
        msg=data_check_string.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        raise TelegramAuthError("Invalid initData signature")

    auth_date_raw = data_map.get("auth_date")
    if not auth_date_raw or not auth_date_raw.isdigit():
        raise TelegramAuthError("Missing or invalid auth_date")

    auth_date = int(auth_date_raw)
    current_time = now_ts if now_ts is not None else time.time()
    if auth_date > current_time + 60:
        raise TelegramAuthError("auth_date is in the future")
    if (current_time - auth_date) > max_age_seconds:
        raise TelegramAuthError("initData has expired")

    user_raw = data_map.get("user")
    if not user_raw:
        raise TelegramAuthError("Missing user payload in initData")

    try:
        user_obj = json.loads(user_raw)
    except json.JSONDecodeError as exc:
        raise TelegramAuthError("Malformed user JSON in initData") from exc

    tg_id = user_obj.get("id")
    if not isinstance(tg_id, int) or tg_id <= 0:
        raise TelegramAuthError("Invalid Telegram user id")

    return TelegramUserPayload(
        telegram_id=tg_id,
        username=user_obj.get("username"),
        first_name=str(user_obj.get("first_name") or "").strip(),
        last_name=user_obj.get("last_name"),
        language_code=user_obj.get("language_code"),
        auth_date=auth_date,
    )


def build_signed_init_data(
    telegram_id: int,
    first_name: str,
    bot_token: str,
    username: str | None = None,
    last_name: str | None = None,
    auth_date: int | None = None,
) -> str:
    """Create a valid Telegram initData string (used in tests and authorized dev mode)."""
    ts = auth_date if auth_date is not None else int(time.time())
    user_payload: dict[str, object] = {
        "id": telegram_id,
        "first_name": first_name,
    }
    if username:
        user_payload["username"] = username
    if last_name:
        user_payload["last_name"] = last_name

    fields = {
        "auth_date": str(ts),
        "query_id": "AAG1234567890",
        "user": json.dumps(user_payload, separators=(",", ":")),
    }
    data_check_string = "\n".join(f"{k}={fields[k]}" for k in sorted(fields.keys()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    signature = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    fields["hash"] = signature
    return urlencode(fields)

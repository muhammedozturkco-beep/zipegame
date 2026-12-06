from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from backend.config import get_settings


def get_webapp_url(room_code: str | None = None, invite_token: str | None = None) -> str:
    settings = get_settings()
    base = settings.telegram_webapp_url.rstrip("/")
    if room_code and invite_token:
        return f"{base}?room={room_code}&invite={invite_token}"
    if room_code:
        return f"{base}?room={room_code}"
    return base


def build_open_webapp_keyboard(room_code: str | None = None, invite_token: str | None = None) -> InlineKeyboardMarkup | None:
    url = get_webapp_url(room_code=room_code, invite_token=invite_token)
    # Telegram Bot API requires public HTTPS URLs for WebAppInfo and inline URL buttons
    if not url.startswith("https://"):
        return None
    btn = InlineKeyboardButton(text="Zipe Game Uygulamasini Ac", web_app=WebAppInfo(url=url))
    return InlineKeyboardMarkup(inline_keyboard=[[btn]])

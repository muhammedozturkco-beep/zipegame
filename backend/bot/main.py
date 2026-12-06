from __future__ import annotations

import logging
from typing import Any

from aiogram import Bot, Dispatcher
from aiogram.types import MenuButtonWebApp, WebAppInfo
from sqlalchemy import select

from backend.bot.handlers import BOT_COMMANDS, bot_router
from backend.bot.keyboards import get_webapp_url
from backend.config import get_settings
from backend.db import AsyncSessionLocal
from backend.models.audit import NotificationTemplate

logger = logging.getLogger("zipe.bot")

_bot: Bot | None = None
_dispatcher: Dispatcher | None = None


def get_bot() -> Bot | None:
    global _bot
    settings = get_settings()
    if not settings.telegram_bot_token or settings.telegram_bot_token == "replace_me":
        return None
    if _bot is None:
        _bot = Bot(token=settings.telegram_bot_token)
    return _bot


def create_dispatcher() -> Dispatcher:
    global _dispatcher
    if _dispatcher is None:
        dp = Dispatcher()
        dp.include_router(bot_router)
        _dispatcher = dp
    return _dispatcher


async def run_bot_polling() -> None:
    bot = get_bot()
    if not bot:
        logger.info("Telegram bot token not configured; bot polling skipped.")
        return
    dp = create_dispatcher()
    await bot.set_my_commands(BOT_COMMANDS)
    webapp_url = get_webapp_url()
    if webapp_url.startswith("https://"):
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="Oyunu Ac", web_app=WebAppInfo(url=webapp_url))
        )
    logger.info("Starting Telegram bot polling (webapp=%s)...", webapp_url)
    await dp.start_polling(bot)


async def send_group_announcement(chat_id: int | None, template_key: str, context: dict[str, Any]) -> None:
    if not chat_id:
        return
    bot = get_bot()
    if not bot:
        return

    async with AsyncSessionLocal() as db:
        res = await db.execute(select(NotificationTemplate).where(NotificationTemplate.key == template_key))
        tpl = res.scalar_one_or_none()
        if not tpl or not tpl.is_enabled:
            return
        try:
            text = tpl.body_template.format(**context)
        except Exception:
            text = tpl.body_template

    try:
        await bot.send_message(chat_id=chat_id, text=text)
    except Exception as exc:
        logger.warning("Failed to send Telegram group message for template=%s: %s", template_key, exc)

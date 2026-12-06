from __future__ import annotations

import asyncio
import logging

from backend.bot.main import run_bot_polling
from backend.config import get_settings


if __name__ == "__main__":
    settings = get_settings()
    logging.basicConfig(level=getattr(logging, settings.log_level, logging.INFO))
    asyncio.run(run_bot_polling())

"""
app/bot/core/notifications.py

Different types of notification is here
"""

import html
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from telegram.error import NetworkError

from app.shared.config import get_settings

from .types import BotApplication

#

settings = get_settings()

logger = logging.getLogger(__name__)


async def notify(app: BotApplication, text: str) -> None:
    """
    A failed notification must never crash anything.
    """
    if not settings.bot_startup_notify_enabled:
        return
    cfg = app.bot_data["cfg"]
    chat_id = cfg.notification_chat_id or settings.bot_owner_user_id
    try:
        await app.bot.send_message(chat_id=chat_id, text=text)
    except NetworkError as exc:  # TimedOut is a subclass of NetworkError
        logger.warning(
            "Notification failed for @%s: %s", app.bot.username, type(exc).__name__
        )
    except Exception:
        logger.exception("Notification failed for @%s", app.bot.username)


async def notify_startup(name: str, app: BotApplication) -> None:
    cfg = app.bot_data["cfg"]
    local = settings.can_use_local_api(cfg)
    server = settings.bot.local_api.server_url if local else "https://api.telegram.org"
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    await notify(
        app,
        f"🚀 <b>@{app.bot.username} started</b> ({name})\n\n"
        f"<b>Owner:</b> {html.escape(settings.owner_name)}\n"
        f"<b>Startup time:</b> {now:%Y-%m-%d %H:%M:%S} IST\n"
        f"<b>API server:</b> {html.escape(server)}\n"
        f"<b>PID:</b> <code>{os.getpid()}</code>",
    )

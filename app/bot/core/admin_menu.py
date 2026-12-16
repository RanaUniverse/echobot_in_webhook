"""
app/bot/core/admin_menu.py

"""

import logging

from telegram import BotCommand, BotCommandScopeChat


from app.shared.config import get_settings
from .types import BotApplication

#

settings = get_settings()

logger = logging.getLogger(__name__)


async def set_admin_menu(app: BotApplication) -> None:
    """Show the admin commands in the "/" menu, only in the owner's chat."""
    try:
        await app.bot.set_my_commands(
            [
                BotCommand("admin", "Admin command list"),
                BotCommand("bot_list", "Show all bots"),
                BotCommand("bot_start", "Start a bot: name"),
                BotCommand("bot_stop", "Stop a bot: name"),
                BotCommand("bot_clone", "Add a bot: name token"),
            ],
            scope=BotCommandScopeChat(settings.bot_owner_user_id),
        )
    except Exception:
        logger.warning("Could not set admin menu for @%s", app.bot.username)

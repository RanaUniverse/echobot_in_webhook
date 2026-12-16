"""
app/bot/handlers/registry.py

Here i will want to add all the handlers.

The one place that lists every handler of this bot.
main.py passes register_all to the core.
"""

from telegram.ext import CommandHandler, MessageHandler, filters

from app.bot.core.types import BotApplication

from .commands import help_command, start
from .commands_admin import admin_help, clone_bot, listbots, startbot, stopbot
from .handlers import echo

from app.shared.config import get_settings

#


settings = get_settings()


def register_all(app: BotApplication) -> None:

    owner = filters.User(settings.bot_owner_user_id)

    app.add_handler(CommandHandler("admin", admin_help, filters=owner))
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("bot_start", startbot, filters=owner))
    app.add_handler(CommandHandler("bot_stop", stopbot, filters=owner))
    app.add_handler(CommandHandler("bot_list", listbots, filters=owner))
    app.add_handler(CommandHandler("bot_clone", clone_bot, filters=owner))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))

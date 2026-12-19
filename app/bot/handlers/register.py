"""
app/bot/handlers/registry.py

Here i will want to add all the handlers.

The one place that lists every handler of this bot.
main.py passes register_all to the core.
"""

from telegram.ext import CommandHandler, MessageHandler, filters

from app.bot.core.admin import register_admin
from app.bot.core.types import BotApplication
from app.shared.config import get_settings

from .commands import help_command, start
from .handlers import echo

#


settings = get_settings()


def register_all(app: BotApplication) -> None:

    app.bot_data["cfg"] = app.bot_data["options"].extra
    register_admin(app)

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))

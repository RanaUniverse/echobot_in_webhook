"""
app/bot/core/builder.py


Builds one Telegram Application for one token.
It does not know which handlers exist; the caller passes them in.
"""

from collections.abc import Callable


from telegram.constants import ParseMode
from telegram.ext import ApplicationBuilder, Defaults


from .types import BotApplication

from app.shared.config import BotConfig, get_settings

settings = get_settings()


def build_app(
    token: str,
    cfg: BotConfig,
    register: Callable[[BotApplication], None],
) -> BotApplication:
    """
    Build one bot with all handlers. Same for every token.
    """

    builder = (
        ApplicationBuilder()
        .defaults(
            Defaults(
                parse_mode=ParseMode.HTML,
            )
        )
        .token(token)
    )

    if settings.can_use_local_api(cfg):
        server = settings.bot.local_api
        builder = (
            builder.base_url(server.base_url)
            .base_file_url(server.base_file_url)
            .local_mode(server.local_mode)
        )

    app = builder.build()

    app.bot_data["cfg"] = cfg
    # i wished register will take the handlers and apply to this bot application
    register(app)
    return app

    # owner = filters.User(settings.bot_owner_user_id)
    # app.add_handler(CommandHandler("admin", admin_help, filters=owner))
    # app.add_handler(CommandHandler("start", start))
    # app.add_handler(CommandHandler("help", help_command))
    # app.add_handler(CommandHandler("bot_start", startbot, filters=owner))
    # app.add_handler(CommandHandler("bot_stop", stopbot, filters=owner))
    # app.add_handler(CommandHandler("bot_list", listbots, filters=owner))
    # app.add_handler(CommandHandler("bot_clone", clone_bot, filters=owner))
    # app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))
    # return app

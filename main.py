"""
Simple Bot to reply to Telegram messages.

First, a few handler functions are defined. Then, those functions are passed to
the Application and registered at their respective places.
Then, the bot is started and runs until we press Ctrl-C on the command line.

Usage:
Basic Echobot example, repeats messages.
Press Ctrl-C on the command line or send a signal to the process to stop the
bot.
"""

from datetime import datetime
from zoneinfo import ZoneInfo
import logging

from telegram import ForceReply, Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
    Defaults,
)
from telegram.constants import ParseMode


from config import settings

#

BOT_TOKEN = settings.bot_token.get_secret_value()


# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
# set higher logging level for httpx to avoid all GET and POST requests being logged
logging.getLogger("httpx").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


# Define a few command handlers. These usually take the two arguments update and
# context.
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a message when the command /start is issued."""
    user = update.effective_user
    await update.message.reply_html(
        rf"Hi {user.mention_html()}!",
        reply_markup=ForceReply(selective=True),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a message when the command /help is issued."""
    await update.message.reply_text("Help!")


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Echo the user message."""
    await update.message.reply_text(update.message.text)


async def notify_admin_on_startup(
    application: Application,  # type: ignore #TODO
) -> None:
    local_api = settings.bot_local_api

    if local_api.enabled:
        api_mode = "Local Bot API"
        api_server = local_api.server_url
    else:
        api_mode = "Official Telegram Bot API"
        api_server = "https://api.telegram.org"

    local_mode = "Enabled" if local_api.enabled and local_api.local_mode else "Disabled"

    startup_time = datetime.now(ZoneInfo("Asia/Kolkata")).strftime(
        "%Y-%m-%d %H:%M:%S IST"
    )

    message = (
        "🚀 <b>Telegram Python Code Runner Bot Started...</b>\n\n"
        f"<b>Owner:</b> {settings.owner_name}\n"
        f"<b>Startup time:</b> {startup_time}\n"
        f"<b>Bot API mode:</b> {api_mode}\n"
        f"<b>Local API server:</b> {api_server}\n"
        f"<b>Local mode:</b> {local_mode}\n"
        "<b>Polling:</b> About to start\n"
    )
    if settings.bot_startup_notify_enabled and settings.bot_owner_user_id:
        await application.bot.send_message(  # type: ignore #TODO
            chat_id=settings.bot_owner_user_id,
            text=message,
        )
    else:
        print("Start notificaiton not send")


def main() -> None:

    local_api = settings.bot_local_api

    my_defaults = Defaults(
        parse_mode=ParseMode.HTML,
    )
    builder = (
        ApplicationBuilder()
        .defaults(my_defaults)
        .token(BOT_TOKEN)
        .post_init(notify_admin_on_startup)  # type: ignore
    )

    if local_api.enabled:
        builder = (
            builder.base_url(f"{local_api.server_url}/bot")
            .base_file_url(f"{local_api.server_url}/file/bot")
            .local_mode(local_api.local_mode)
        )

    application = builder.build()

    # on different commands - answer in Telegram
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))

    # on non command i.e message - echo the message on Telegram
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))

    # Run the bot until the user presses Ctrl-C
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()

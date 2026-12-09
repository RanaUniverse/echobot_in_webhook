"""
Simple Bot to reply to Telegram messages.

This Echobot Example i keep to make multiple bots running here
form this single module
Bot Tokens need to pass as list of bot-tokens
"""

import asyncio
import json
import signal
from datetime import datetime
from zoneinfo import ZoneInfo
import logging
import os
from typing import Any, TypeAlias
from pathlib import Path
import html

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
from telegram.error import NetworkError, InvalidToken


from config import settings

#

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


BotAppication: TypeAlias = Application[
    Any,
    Any,
    Any,
    Any,
    Any,
    Any,
]

BOT_TOKEN = settings.bot_token.get_secret_value()

bots: dict[str, BotAppication] = {}  # username -> app
bots_lock = asyncio.Lock()  # one add/remove at a time
EXTRA_TOKENS_FILE = Path("extra_tokens.json")


def load_extra_tokens() -> list[str]:
    try:
        return json.loads(EXTRA_TOKENS_FILE.read_text())
    except FileNotFoundError:
        return []


def save_extra_tokens(tokens: list[str]) -> None:
    EXTRA_TOKENS_FILE.write_text(json.dumps(tokens))
    EXTRA_TOKENS_FILE.chmod(0o600)  # Owner only file permission


async def quiet_cleanup(app: BotAppication) -> None:
    try:
        if app.updater and app.updater.running:
            await app.updater.stop()
        if app.running:
            await app.stop()
        await app.shutdown()
    except Exception:
        pass


async def add_bot(token: str) -> BotAppication:
    """Validate, start and register one bot. Raises on failure, leaving nothing running."""
    async with bots_lock:
        app = build_app(token)
        try:
            await app.initialize()  # token check happens here
            if app.bot.username in bots:
                raise ValueError("already running")

            assert app.updater is not None
            await app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
            await app.start()
        except BaseException:
            await quiet_cleanup(app)
            raise
        bots[app.bot.username] = app
        return app


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Send a message when the command /start is issued.
    """
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not message or not chat or not user:
        return

    await message.reply_html(
        f"Hi {user.mention_html()}!",
        reply_markup=ForceReply(selective=True),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Send a message when the command /help is issued.
    """
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not message or not chat or not user:
        return

    await message.reply_text("Help!")


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Echo the user message with capital.
    """
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not message or not chat or not user:
        return

    await message.reply_text(message.text.upper())  # type: ignore


async def clone_bot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat
    if not message or not user or not chat:
        return

    async def reply(text: str) -> None:
        await context.bot.send_message(chat_id=chat.id, text=text)

    if user.id != settings.bot_owner_user_id:
        await reply("Thanks YOu are not allowed to do bye")
        return

    if not context.args:
        await reply(html.escape("Usage: /clone_bot <bot-token>"))
        return

    token = context.args[0]
    try:
        pass
        # i will decide if i want to remove the msg or not
        # await message.delete()            # remove the token from the chat history

    except Exception:
        pass

    try:
        app = await add_bot(token)
    except InvalidToken:
        await reply("❌ Invalid token")
        return
    except NetworkError:
        await reply("❌ Network error, try again")
        return
    except ValueError as exc:
        await reply(f"⚠️ {exc}")
        return
    except Exception as exc:
        await reply(
            f"❌ Failed: {type(exc).__name__}"
        )  # never print str(exc): it can hold the token
        return

    extra = load_extra_tokens()
    if token not in extra and token not in settings.bot_token_list:
        extra.append(token)
        save_extra_tokens(extra)

    await reply(f"✅ @{app.bot.username} is live")


# Some Nofity i use for bot start or shut down
async def notify_admin_on_startup(
    application: BotAppication,
) -> None:

    pid = os.getpid()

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
        f"<b>Polling:</b> About to start\n"
        f"<b>PID:</b> <code>{pid}</code>\n"
    )
    if settings.bot_startup_notify_enabled and settings.bot_owner_user_id:
        await application.bot.send_message(  # type: ignore #TODO
            chat_id=settings.bot_owner_user_id,
            text=message,
        )
    else:
        print("Start notificaiton not send")


async def notify_admin_on_shutdown(app: BotAppication, reason: str) -> None:
    if not (settings.bot_startup_notify_enabled and settings.bot_owner_user_id):
        return
    try:
        await app.bot.send_message(
            chat_id=settings.bot_owner_user_id,
            text=(
                f"🛑 <b>Bot @{app.bot.username} stopping</b>\n\n"
                f"<b>Reason:</b> {reason}\n"
                f"<b>PID:</b> <code>{os.getpid()}</code>"
            ),
        )
    except Exception:
        # never let a failed notification block cleanup
        logger.exception("Shutdown notice failed for @%s", app.bot.username)


async def stop_app(app: BotAppication, reason: str) -> None:
    name = app.bot.username
    try:
        if app.updater and app.updater.running:
            await app.updater.stop()
            logger.info("@%s: polling stopped", name)
        if app.running:
            await app.stop()
        await notify_admin_on_shutdown(app, reason)
        await app.shutdown()
        logger.info("@%s: shutdown complete", name)
    except Exception:
        logger.exception("@%s: error while stopping", name)


def build_app(token: str) -> BotAppication:
    """
    Build one bot with all handlers. Same for every token.
    """

    local_api = settings.bot_local_api

    builder = (
        ApplicationBuilder().defaults(Defaults(parse_mode=ParseMode.HTML)).token(token)
    )
    if local_api.enabled:
        builder = (
            builder.base_url(f"{local_api.server_url}/bot")
            .base_file_url(f"{local_api.server_url}/file/bot")
            .local_mode(local_api.local_mode)
        )

    app = builder.build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("stopbot", stopbot))
    app.add_handler(CommandHandler("listbots", listbots))
    app.add_handler(CommandHandler("clone_bot", clone_bot))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))
    return app


async def stopbot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return

    if user.id != settings.bot_owner_user_id:
        await message.reply_text("Not Allowed")

    if not context.args:
        await message.reply_text("Usage: /stopbot :username:")
        return

    name = context.args[0].lstrip("@")
    target = bots.get(name)
    if not target:
        await message.reply_text(f"Unknown bot: {name}")
        return

    await message.reply_text(f"Stopping @{name} ...")
    # run in a separate task: a bot can't await its own shutdown inside its own handler
    asyncio.create_task(stop_app(target, "stopped by owner command"))
    bots.pop(name, None)


async def listbots(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    message = update.effective_message
    if not message or not user or user.id != settings.bot_owner_user_id:
        return
    stop_msg = f"To Stop any bot please write /stopbot :bot_username:"
    await message.reply_text(
        "Running:\n" + "\n".join(f"@{n}" for n in bots) + "\n" + stop_msg
    )


async def run_all() -> None:
    tokens = list(dict.fromkeys(settings.bot_token_list + load_extra_tokens()))
    apps = [build_app(t) for t in tokens]

    initialized: list[BotAppication] = []

    stop = asyncio.Event()
    stop_reason = "normal exit"

    def request_stop(sig: signal.Signals) -> None:
        nonlocal stop_reason
        stop_reason = f"received {sig.name}"
        stop.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, request_stop, sig)

    try:
        for i, app in enumerate(apps, start=1):
            await app.initialize()
            initialized.append(app)
            logger.info("Initialized @%s (#%d)", app.bot.username, i)
            bots[app.bot.username] = app
            await notify_admin_on_startup(app)

        for app in apps:
            assert app.updater is not None
            await app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
            await app.start()
            logger.info("Bot @%s is live", app.bot.username)

        await stop.wait()

    except Exception as exc:
        stop_reason = f"crash: {type(exc).__name__}"
        raise
    finally:
        logger.info("Stopping %d bot(s): %s", len(initialized), stop_reason)
        await asyncio.gather(*(stop_app(a, stop_reason) for a in initialized))


def main() -> None:
    asyncio.run(run_all())


if __name__ == "__main__":
    main()

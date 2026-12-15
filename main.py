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
import os
from typing import Any, TypeAlias
from pathlib import Path
import html
import re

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


from config import settings, BotConfig
from log import logger

#


BotApplication: TypeAlias = Application[
    Any,
    Any,
    Any,
    Any,
    Any,
    Any,
]


running_bots: dict[str, BotApplication] = {}  # username -> app
running_lock = asyncio.Lock()  # one add/remove at a time
background_tasks: set[asyncio.Task[None]] = set()

JSON_FILE_NAME = "extra_tokens.json"
SAVED_JSON_FILE = Path(__file__).resolve().parent / JSON_FILE_NAME
NAME_RE = re.compile(r"[a-z0-9_]{1,32}")


def load_saved_tokens() -> dict[str, str]:
    """
    Cloned bots information: as name -> token
    """
    try:
        data = json.loads(SAVED_JSON_FILE.read_text())

    except FileNotFoundError:
        return {}

    return data


def save_saved(data: dict[str, str]) -> None:
    tmp = SAVED_JSON_FILE.with_suffix(".tmp")
    tmp.touch(mode=0o600)
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(SAVED_JSON_FILE)


def all_tokens() -> dict[str, str]:
    """.env wins if the same name is in both places."""
    env = {n: t.get_secret_value() for n, t in settings.bot.tokens.items()}
    return {**load_saved_tokens(), **env}


async def quiet_cleanup(app: BotApplication) -> None:
    try:
        if app.updater and app.updater.running:
            await app.updater.stop()
        if app.running:
            await app.stop()
        await app.shutdown()

    except Exception:
        logger.warning("Quiet Cleanup is Not stop properly")
        pass


async def add_bot(name: str, token: str) -> BotApplication:
    """
    Start one bot. Raises on failure, leaving nothing running.
    """

    async with running_lock:
        if name in running_bots:
            raise ValueError("already running")
        app = build_app(token, settings.config_for(name))
        try:
            await app.initialize()  # token check happens here
            if any(a.bot.username == app.bot.username for a in running_bots.values()):
                raise ValueError("this bot already runs under another name")
            assert app.updater is not None
            await app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
            await app.start()
        except BaseException:
            await quiet_cleanup(app)
            raise
        running_bots[name] = app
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


async def notify(app: BotApplication, text: str) -> None:
    """
    A failed notification must never crash anything.
    """

    if not settings.bot_startup_notify_enabled:
        return
    cfg: BotConfig = app.bot_data["cfg"]
    chat_id = cfg.notification_chat_id or settings.bot_owner_user_id
    try:
        await app.bot.send_message(chat_id=chat_id, text=text)
    except Exception:
        logger.exception("Notification failed for @%s", app.bot.username)


async def notify_startup(name: str, app: BotApplication) -> None:
    cfg: BotConfig = app.bot_data["cfg"]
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


async def try_start(name: str, token: str) -> str:
    """Start a bot and return a message that is safe to show."""
    try:
        app = await add_bot(name, token)
    except InvalidToken:
        return "❌ Invalid token"
    except NetworkError:
        return "❌ Network error, try again"
    except ValueError as exc:
        return f"⚠️ {html.escape(str(exc))}"
    except Exception as exc:  # never show str(exc): it can hold the token
        return f"❌ Failed: {type(exc).__name__}"
    logger.info("%s is live as @%s", name, app.bot.username)
    await notify_startup(name, app)
    return f"✅ {name} is live as @{app.bot.username}"


async def stop_app(app: BotApplication, reason: str) -> None:
    username = app.bot.username
    try:
        if app.updater and app.updater.running:
            await app.updater.stop()
            logger.info("@%s: polling stopped", username)
        if app.running:
            await app.stop()
        await notify(
            app, f"🛑 <b>@{username} stopping</b>\n<b>Reason:</b> {html.escape(reason)}"
        )
        await app.shutdown()
        logger.info("@%s: shutdown complete", username)
    except Exception:
        logger.exception("@%s: error while stopping", username)


ADMIN_HELP = (
    "<b>Admin commands</b>\n\n"
    "/bot_list - all bots, 🟢 running 🔴 stopped\n"
    "/bot_start &lt;name&gt; - start a saved bot\n"
    "/bot_stop &lt;name&gt; - stop a running bot until restart or /bot_start\n"
    "/bot_clone &lt;name&gt; &lt;token&gt; - add a new bot and save it\n"
    "/admin - this list"
)


async def admin_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if message:
        await message.reply_text(ADMIN_HELP)


def build_app(token: str, cfg: BotConfig) -> BotApplication:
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

    owner = filters.User(settings.bot_owner_user_id)
    app = builder.build()

    app.bot_data["cfg"] = cfg

    app.add_handler(CommandHandler("admin", admin_help, filters=owner))
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("bot_start", startbot, filters=owner))
    app.add_handler(CommandHandler("bot_stop", stopbot, filters=owner))
    app.add_handler(CommandHandler("bot_list", listbots, filters=owner))
    app.add_handler(CommandHandler("bot_clone", clone_bot, filters=owner))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))
    return app


# ---------- owner commands ----------
async def clone_bot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    chat = update.effective_chat
    if not message or not chat:
        return
    args = context.args or []
    if len(args) != 2:
        await message.reply_text(html.escape("Usage: /bot_clone <name> <token>"))
        return

    name, token = args[0].lower(), args[1]
    try:
        await message.delete()  # keep the token out of the chat history
    except Exception:
        pass

    known = all_tokens()
    if not NAME_RE.fullmatch(name):
        result = "Name: only a-z, 0-9 and _, up to 32 characters"
    elif name in known:
        result = f"The name {name} is already used"
    elif token in known.values():
        result = "This token is already saved under another name"
    else:
        result = await try_start(name, token)
        if name in running_bots:  # save only tokens that really work
            save_saved({**load_saved_tokens(), name: token})

    await context.bot.send_message(chat_id=chat.id, text=result)


async def startbot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return
    if not context.args:
        await message.reply_text("Usage: /bot_start name")
        return
    name = context.args[0].lower()
    token = all_tokens().get(name)
    if not token:
        await message.reply_text(f"Unknown name: {html.escape(name)}")
        return
    await message.reply_text(await try_start(name, token))


async def stopbot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return
    if not context.args:
        await message.reply_text("Usage: /bot_stop name")
        return
    name = context.args[0].lower()
    target = running_bots.pop(name, None)
    if not target:
        await message.reply_text(f"Not running_bots: {html.escape(name)}")
        return
    await message.reply_text(f"Stopping {name} ...")
    # separate task: a bot can't await its own shutdown inside its own handler
    task = asyncio.create_task(stop_app(target, "stopped by owner command"))
    background_tasks.add(task)
    task.add_done_callback(background_tasks.discard)


async def listbots(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return
    lines = [
        (
            f"🟢 {name} @{running_bots[name].bot.username}"
            if name in running_bots
            else f"🔴 {name}"
        )
        for name in all_tokens()
    ]
    await message.reply_text("\n".join(lines) or "No bots")


async def run_all() -> None:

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
        for name, token in all_tokens().items():
            result = await try_start(name, token)  # one bad bot won't stop others
            if name not in running_bots:
                logger.error("%s: %s", name, result)
        if running_bots:
            await stop.wait()
        else:
            logger.error("No bot could be started")
    finally:
        await asyncio.gather(
            *background_tasks,
            *(stop_app(a, stop_reason) for a in running_bots.values()),
        )


def main() -> None:
    asyncio.run(run_all())


if __name__ == "__main__":

    main()

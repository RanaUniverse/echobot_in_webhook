"""
app/bot/core/runner.py

Starts, stops and announces bots.
It does not know which handlers exist; state.register_handlers gives them.
"""

import asyncio
import html
import logging

from telegram import Update
from telegram.error import InvalidToken, NetworkError

from . import storage
from . import state
from .builder import build_app
from .types import BotApplication
from app.shared.config import get_settings
from .notifications import notify, notify_startup

#


logger = logging.getLogger(__name__)
settings = get_settings()


async def quiet_cleanup(app: BotApplication) -> None:
    """
    Best-effort cleanup of a bot that failed to start.
    """

    try:
        if app.updater and app.updater.running:
            await app.updater.stop()
        if app.running:
            await app.stop()
        await app.shutdown()
    except Exception:
        logger.warning("Quiet cleanup did not finish properly")


async def add_bot(name: str, token: str) -> BotApplication:
    """
    Start one bot. Raises on failure, leaving nothing running.
    """
    if state.register_handlers is None:
        raise RuntimeError("main.py must set state.register_handlers first")

    async with state.running_lock:
        if name in state.running_bots:
            raise ValueError("already running")
        app = build_app(
            token,
            settings.config_for(name),
            state.register_handlers,
        )
        try:
            await app.initialize()  # the token check happens here
            if any(
                a.bot.username == app.bot.username for a in state.running_bots.values()
            ):
                raise ValueError("this bot already runs under another name")
            assert app.updater is not None
            await app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
            await app.start()
        except BaseException:
            await quiet_cleanup(app)
            raise
        state.running_bots[name] = app
        return app


async def try_start(name: str, token: str) -> str:
    """
    It will take the name for read and token to start the bot
    Start a bot and return a message that is safe to show.
    """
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


def stop_in_background(app: BotApplication, reason: str) -> None:
    """
    A bot cannot await its own shutdown inside its own handler.
    """
    task = asyncio.create_task(stop_app(app, reason))
    state.background_tasks.add(task)
    task.add_done_callback(state.background_tasks.discard)


async def start_all() -> None:
    for name, token in storage.all_tokens().items():
        result = await try_start(name, token)
        if name not in state.running_bots:
            logger.error("%s: %s", name, result)
    if not state.running_bots:
        logger.error("No bot could be started")


async def stop_all(reason: str) -> None:
    await asyncio.gather(
        *state.background_tasks,
        *(stop_app(a, reason) for a in list(state.running_bots.values())),
    )

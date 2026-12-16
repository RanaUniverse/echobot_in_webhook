"""
Simple Bot to reply to Telegram messages.

This Echobot Example i keep to make multiple bots running here
form this single module
Bot Tokens need to pass as list of bot-tokens
"""

import asyncio
import signal
import logging


from app.shared.config import get_settings
from app.shared.log import setup_logging
from app.bot.core.runner import start_all, stop_all
from app.bot.core.state import running_bots
from app.bot.core import state
from app.bot.handlers.register import register_all

#

# i am running this at beginning so that all later logging will
# be formated properly later
setup_logging()

logger = logging.getLogger(__name__)
settings = get_settings()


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
        await start_all()
        if running_bots:
            await stop.wait()
        else:
            logger.error("No bot could be started")
    finally:
        await stop_all(stop_reason)


def main() -> None:
    state.register_handlers = register_all
    asyncio.run(run_all())


if __name__ == "__main__":

    main()

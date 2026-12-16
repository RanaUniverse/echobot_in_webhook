"""
app/bot/core/state.py


state.py work, because every file that imports state sees the same objects:
"""

import asyncio

from collections.abc import Callable


from .types import BotApplication

#


# Every bot that is running right now: name -> application
running_bots: dict[str, BotApplication] = {}

# Only one bot may be added or removed at a time
running_lock = asyncio.Lock()

# Shutdown tasks that run in the background (kept so Python does not delete them)
background_tasks: set[asyncio.Task[None]] = set()

# The function that adds handlers to a bot.
# None = not set yet. main.py sets it once at startup.
register_handlers: Callable[[BotApplication], None] | None = None

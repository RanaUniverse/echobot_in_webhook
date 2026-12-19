"""
multibot

Run many Telegram bots (python-telegram-bot) inside ONE Python process,
and control them from chat with owner-only admin commands.

This folder is self-contained: it imports only `telegram`, the standard
library and itself. Copy it into any project, then see README.md.

Public API:
    BotManager      start / stop / list / clone bots
    CoreSettings    everything the manager needs, passed in from outside
    BotOptions      per-bot options (local API server, notify chat, extra)
    LocalApi        optional local Telegram Bot API server settings
    register_admin  add /admin, /bot_list, /bot_start, /bot_stop, /bot_clone
"""

from .admin import register_admin
from .manager import BotManager
from .models import BotOptions, CoreSettings, LocalApi
from .types import BotApplication, BotName, BotToken, TokenMap

__all__ = [
    "BotApplication",
    "BotManager",
    "BotName",
    "BotOptions",
    "BotToken",
    "CoreSettings",
    "LocalApi",
    "TokenMap",
    "register_admin",
]

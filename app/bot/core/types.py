"""
app/bot/core/types.py

Different types of import is here
"""

from typing import Any, TypeAlias


from telegram.ext import Application

#

BotApplication: TypeAlias = Application[
    Any,
    Any,
    Any,
    Any,
    Any,
    Any,
]

"""
app/bot/handlers/handlers.py

Here i will make differn normal handlers for users

"""

from telegram import Update

from telegram.ext import ContextTypes

#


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

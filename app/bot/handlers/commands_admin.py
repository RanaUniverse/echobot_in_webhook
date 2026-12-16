"""
app/bot/handlers/commands_admin.py

Owner-only commands: list, start, stop and clone bots.
"""

import html

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.core import runner, state, storage

ADMIN_HELP = (
    "<b>Admin commands</b>\n\n"
    "/bot_list - all bots, 🟢 running 🔴 stopped\n"
    "/bot_start &lt;name&gt; - start a saved bot\n"
    "/bot_stop &lt;name&gt; - stop a running bot until restart or /bot_start\n"
    "/bot_clone &lt;name&gt; &lt;token&gt; - add a new bot and save it\n"
    "/admin - this list"
)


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
        # keep the token out of the chat history
        # await message.delete()
        pass
    except Exception:
        pass

    known = storage.all_tokens()
    if not storage.is_valid_name(name):
        result = "Name: only a-z, 0-9 and _, up to 32 characters"
    elif name in known:
        result = f"The name {html.escape(name)} is already used"
    elif token in known.values():
        result = "This token is already saved under another name"
    else:
        result = await runner.try_start(name, token)
        if name in state.running_bots:  # save only tokens that really work
            storage.add_saved(name, token)

    await context.bot.send_message(chat_id=chat.id, text=result)


async def startbot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return
    if not context.args:
        await message.reply_text("Usage: /bot_start name")
        return
    name = context.args[0].lower()
    token = storage.all_tokens().get(name)
    if not token:
        await message.reply_text(f"Unknown name: {html.escape(name)}")
        return
    await message.reply_text(await runner.try_start(name, token))


async def stopbot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return
    if not context.args:
        await message.reply_text("Usage: /bot_stop name")
        return
    name = context.args[0].lower()
    target = state.running_bots.pop(name, None)
    if not target:
        await message.reply_text(f"Not running: {html.escape(name)}")
        return
    await message.reply_text(f"Stopping {html.escape(name)} ...")
    runner.stop_in_background(target, "stopped by owner command")


async def listbots(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return
    lines = [
        (
            f"🟢 {name} @{state.running_bots[name].bot.username}"
            if name in state.running_bots
            else f"🔴 {name}"
        )
        for name in storage.all_tokens()
    ]
    await message.reply_text("\n".join(lines) or "No bots")


async def admin_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if message:
        await message.reply_text(ADMIN_HELP)

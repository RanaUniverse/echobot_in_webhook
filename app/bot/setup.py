"""
app/bot/setup.py

The only place that knows both worlds: your settings and the core.
It turns your settings into plain CoreSettings and builds the manager.
"""

from app.bot.core.manager import BotManager
from app.bot.core.models import BotOptions, CoreSettings, LocalApi
from app.bot.handlers.register import register_all
from app.shared.config import get_settings


def build_manager() -> BotManager:
    settings = get_settings()

    def options_for(name: str) -> BotOptions:
        cfg = settings.config_for(name)
        api = settings.bot.local_api
        return BotOptions(
            local_api=(
                LocalApi(api.server_url, api.local_mode)
                if settings.can_use_local_api(cfg)
                else None
            ),
            notify_chat_id=cfg.notification_chat_id,
            extra=cfg,
        )

    return BotManager(
        CoreSettings(
            owner_id=settings.bot_owner_user_id,
            owner_name=settings.owner_name,
            tokens_file=settings.tokens_file,
            notify_enabled=settings.bot_startup_notify_enabled,
            timezone="Asia/Kolkata",
            env_tokens={
                n: t.get_secret_value() for n, t in settings.bot.tokens.items()
            },
            options_for=options_for,
            register=register_all,
        )
    )

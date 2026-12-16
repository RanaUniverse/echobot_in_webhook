# config.py

import logging
from typing import Any
from functools import lru_cache
from pathlib import Path


from pydantic import (
    Field,
    SecretStr,
    BaseModel,
    ConfigDict,
    model_validator,
)
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

logger = logging.getLogger(__name__)

#


BotName = str
BotToken = SecretStr


class LocalBotApiSettings(BaseModel):
    """
    Settings for the self-hosted Telegram Bot API server.
    When enabled=False the bot talks to api.telegram.org as normal.
    """

    enabled: bool = Field(
        default=False,
        description="Use my own local Bot API server instead of api.telegram.org",
    )

    server_url: str = Field(
        default="http://localhost:8081",
        description="Where the local Bot API server is reachable, no trailing slash. "
        "In Docker compose with two containers this becomes http://telegram-bot-api:8081",
    )

    local_mode: bool = Field(
        default=True,
        description="True only if the bot can read the same filesystem as the "
        "Bot API server (same machine, or a shared volume at the same path).",
    )

    @property
    def base_url(self) -> str:
        return f"{self.server_url.rstrip('/')}/bot"

    @property
    def base_file_url(self) -> str:
        return f"{self.server_url.rstrip('/')}/file/bot"


class BotSettings(BaseModel):
    """This say all the bots how will works"""

    tokens: dict[BotName, SecretStr] = Field(default_factory=dict)  # name -> token
    local_api: LocalBotApiSettings = Field(default_factory=LocalBotApiSettings)


class BotConfig(BaseModel):
    """
    Behaviour of one bot,
    looks as if from bots.toml file
    First 2 will be in [defaults] section in the toml file
    """

    model_config = ConfigDict(extra="forbid")

    use_local_api: bool = False
    notification_chat_id: int | None = None

    show_song_caption: bool = True
    start_text: str | None = None
    start_video_file_id: str | None = None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        toml_file="bots.toml",
        extra="ignore",
    )
    tokens_file: Path = Path("data/extra_tokens.json")
    owner_name: str = "Rana Universe Python Owner"
    bot_startup_notify_enabled: bool = True
    bot_owner_user_id: int = Field(
        description="This is who will control the bot most from where i will "
        "want to run or stop the bots",
    )

    bot: BotSettings = Field(
        description="This includes the each bot token and based settings",
    )
    defaults: dict[str, Any] = Field(
        default_factory=dict,
        description="The bots which have not toml values will use this from .toml file",
    )
    bots: dict[BotName, BotConfig] = Field(
        default_factory=dict,
        description="This is coming from the toml",
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """
        I add this so that my toml file can be read here
        """
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            TomlConfigSettingsSource(settings_cls),
        )

    @model_validator(mode="before")
    @classmethod
    def apply_defaults(cls, data: dict[str, Any]) -> dict[str, Any]:
        """
        Copy [defaults] into every [bots.<name>] section.
        """
        defaults = data.get("defaults", {})
        data["bots"] = {
            name: {**defaults, **values}
            for name, values in data.get("bots", {}).items()
        }
        return data

    def config_for(self, name: BotName) -> BotConfig:
        """
        The bot's own section, otherwise plain defaults
        if the name matches this will give the settings from the toml
        else defautls from the toml's defautls section
        """
        return self.bots.get(name) or BotConfig(**self.defaults)

    def can_use_local_api(self, cfg: BotConfig) -> bool:
        """
        True only if the main switch AND this bot's switch are on.
        """
        return self.bot.local_api.enabled and cfg.use_local_api

    @model_validator(mode="after")
    def warn_unused_sections(self) -> "Settings":
        unused = self.bots.keys() - self.bot.tokens.keys()
        if unused:
            logger.warning("bots.toml sections without a token: %s", sorted(unused))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore


# if __name__ == "__main__":
#     settings = get_settings()
#     print(settings)
#     x = settings.config_for("supravat")
#     print(x)
#     print(settings.can_use_local_api(x))

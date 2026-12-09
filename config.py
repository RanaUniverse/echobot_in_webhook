from pydantic import Field, SecretStr, BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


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


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    owner_name: str = "Rana Universe Python Owner"

    bot_token: SecretStr
    bot_local_api: LocalBotApiSettings = Field(
        default_factory=LocalBotApiSettings,
    )

    bot_startup_notify_enabled: bool = True
    bot_owner_user_id: int
    bot_tokens: SecretStr

    @property
    def bot_token_list(self) -> list[str]:
        return [
            t.strip()
            for t in self.bot_tokens.get_secret_value().split(",")
            if t.strip()
        ]


settings = Settings()  # type: ignore[call-arg]

"""
app/bot/core/storage.py

Bot names and tokens: validate a name, read and write the saved-token
file, and combine saved tokens with the .env tokens.
"""

import json
import re

from app.shared.config import get_settings

#

settings = get_settings()


NAME_RE = re.compile(r"[a-z0-9_]{1,32}")


def is_valid_name(name: str) -> bool:
    return NAME_RE.fullmatch(name) is not None


def load_saved_tokens() -> dict[str, str]:
    """Cloned bots: name -> token."""
    try:
        return json.loads(settings.tokens_file.read_text())
    except FileNotFoundError:
        return {}


def save_saved(data: dict[str, str]) -> None:
    path = settings.tokens_file
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    # 0o600: only the owner can read it. The file is created private
    # from the first byte, because a token is a secret.
    tmp.touch(mode=0o600)
    tmp.chmod(0o600)
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


def add_saved(name: str, token: str) -> None:
    save_saved({**load_saved_tokens(), name: token})


def all_tokens() -> dict[str, str]:
    """.env wins if the same name is in both places."""
    env = {n: t.get_secret_value() for n, t in settings.bot.tokens.items()}
    return {**load_saved_tokens(), **env}

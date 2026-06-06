from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, HttpUrl, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str = Field(min_length=20)
    target_chat_id: str = Field(
        description="Telegram channel or group id, for example @channel or -100..."
    )
    allowed_user_ids: Annotated[list[int], NoDecode] = Field(default_factory=list)
    allow_all_users: bool = False

    telegram_proxy_url: str | None = None

    deepseek_api_key: str | None = None
    deepseek_base_url: HttpUrl = HttpUrl("https://api.deepseek.com")
    deepseek_model: str = "deepseek-chat"
    ai_request_timeout_seconds: float = Field(default=30.0, gt=0)

    voice_volume_gain: float = Field(default=1.8, gt=0, le=10)
    temp_dir: Path = Path("/tmp/daddy-bot")
    ffmpeg_binary: str = "auto"

    max_messages_per_text: int = Field(default=2, ge=1, le=2)
    telegram_text_limit: int = Field(default=4096, ge=1000, le=4096)

    @field_validator("telegram_proxy_url", "deepseek_api_key", mode="before")
    @classmethod
    def empty_string_to_none(cls, value: object) -> object:
        """Treat empty optional string environment variables as unset."""
        if value == "":
            return None
        return value

    @field_validator("allowed_user_ids", mode="before")
    @classmethod
    def parse_allowed_user_ids(cls, value: object) -> object:
        """Parse comma-separated Telegram user ids from environment variables."""
        if value is None or value == "":
            return []
        if isinstance(value, int) and not isinstance(value, bool):
            return [value]
        if isinstance(value, str):
            return [int(item.strip()) for item in value.split(",") if item.strip()]
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()

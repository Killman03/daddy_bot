import pytest

from daddy_bot.config import Settings
from daddy_bot.services.text_formatter import BasicTextFormatter
from daddy_bot.utils.telegram_text import TextSplitError, split_telegram_text


@pytest.mark.asyncio
async def test_basic_text_formatter_normalizes_text() -> None:
    formatter = BasicTextFormatter()

    result = await formatter.format("  привет   мир !\n\n\nкак дела?я тут  ")

    assert result == "Привет мир!\n\nкак дела? я тут"


def test_split_telegram_text_prefers_paragraph_boundary() -> None:
    text = "Первый абзац.\n\nВторой."

    result = split_telegram_text(text, limit=20, max_parts=2)

    assert result == ["Первый абзац.", "Второй."]


def test_split_telegram_text_rejects_too_long_text() -> None:
    with pytest.raises(TextSplitError):
        split_telegram_text("a" * 25, limit=10, max_parts=2)


def test_settings_parses_allowed_user_ids() -> None:
    settings = Settings(
        bot_token="1234567890:abcdefghijklmnopqrstuvwxyz",
        target_chat_id="@target",
        allowed_user_ids="1, 2,3",
    )

    assert settings.allowed_user_ids == [1, 2, 3]


def test_settings_accepts_single_numeric_allowed_user_id() -> None:
    settings = Settings(
        bot_token="1234567890:abcdefghijklmnopqrstuvwxyz",
        target_chat_id="@target",
        allowed_user_ids=5717967396,
    )

    assert settings.allowed_user_ids == [5717967396]


def test_settings_treats_empty_optional_strings_as_unset() -> None:
    settings = Settings(
        bot_token="1234567890:abcdefghijklmnopqrstuvwxyz",
        target_chat_id="@target",
        telegram_proxy_url="",
        deepseek_api_key="",
    )

    assert settings.telegram_proxy_url is None
    assert settings.deepseek_api_key is None

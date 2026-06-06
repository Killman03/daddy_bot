from __future__ import annotations

import re
from typing import Protocol

from openai import AsyncOpenAI

from daddy_bot.config import Settings


class TextFormatter(Protocol):
    """Formats incoming user text before publishing."""

    async def format(self, text: str) -> str:
        """Return publication-ready text."""


class BasicTextFormatter:
    """Lightweight local formatter used when AI credentials are not configured."""

    _space_re = re.compile(r"[ \t]+")
    _blank_lines_re = re.compile(r"\n{3,}")
    _space_before_punctuation_re = re.compile(r"\s+([,.!?;:])")
    _missing_space_after_punctuation_re = re.compile(r"([,.!?;:])(?=\S)")

    async def format(self, text: str) -> str:
        """Normalize whitespace, punctuation spacing and paragraph shape."""
        formatted = text.replace("\r\n", "\n").replace("\r", "\n")
        formatted = "\n".join(
            self._space_re.sub(" ", line).strip() for line in formatted.split("\n")
        )
        formatted = self._blank_lines_re.sub("\n\n", formatted).strip()
        formatted = self._space_before_punctuation_re.sub(r"\1", formatted)
        formatted = self._missing_space_after_punctuation_re.sub(r"\1 ", formatted)
        return _capitalize_first_letter(formatted)


class DeepSeekTextFormatter:
    """Text formatter backed by DeepSeek's OpenAI-compatible API."""

    def __init__(self, settings: Settings) -> None:
        """Initialize an async OpenAI-compatible client.

        Args:
            settings: Application settings with DeepSeek credentials and model name.
        """
        if settings.deepseek_api_key is None:
            raise ValueError("DeepSeek API key is required for DeepSeekTextFormatter.")
        self._client = AsyncOpenAI(
            api_key=settings.deepseek_api_key,
            base_url=str(settings.deepseek_base_url),
            timeout=settings.ai_request_timeout_seconds,
        )
        self._model = settings.deepseek_model

    async def format(self, text: str) -> str:
        """Correct and format text into one compact channel-ready post."""
        response = await self._client.chat.completions.create(
            model=self._model,
            temperature=0.2,
            max_tokens=1800,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Ты редактор русскоязычного Telegram-канала. Исправь орфографию, "
                        "пунктуацию и стилистику, сохрани смысл и факты. Оформи текст красиво: "
                        "короткие абзацы, ясная структура, без Markdown, HTML, эмодзи и хэштегов, "
                        "если их не было в исходном тексте. Верни только готовый текст публикации."
                    ),
                },
                {"role": "user", "content": text},
            ],
        )
        content = response.choices[0].message.content or ""
        return content.strip()


def build_text_formatter(settings: Settings) -> TextFormatter:
    """Build the best available text formatter for configured settings."""
    if settings.deepseek_api_key:
        return DeepSeekTextFormatter(settings)
    return BasicTextFormatter()


def _capitalize_first_letter(text: str) -> str:
    """Capitalize the first alphabetic character while preserving leading punctuation."""
    for index, char in enumerate(text):
        if char.isalpha():
            return f"{text[:index]}{char.upper()}{text[index + 1:]}"
    return text
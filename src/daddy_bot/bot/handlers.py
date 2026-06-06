from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile, Message

from daddy_bot.config import Settings
from daddy_bot.services.text_formatter import BasicTextFormatter, TextFormatter
from daddy_bot.services.voice_processor import VoiceProcessingError, VoiceProcessor
from daddy_bot.utils.telegram_text import TextSplitError, split_telegram_text

logger = logging.getLogger(__name__)


def build_router(
    *,
    settings: Settings,
    text_formatter: TextFormatter,
    voice_processor: VoiceProcessor,
) -> Router:
    """Build message router with injected application services."""
    router = Router(name="publisher")

    @router.message(CommandStart())
    async def start(message: Message) -> None:
        """Explain bot usage to an authorized user."""
        if not _is_allowed(message, settings):
            await message.answer(
                "Доступ запрещён. Добавьте ваш Telegram user id в ALLOWED_USER_IDS."
            )
            return
        await message.answer(
            "Отправьте текст для редактуры и публикации в канал. "
            "Голосовое сообщение будет усилено по громкости и опубликовано отдельно."
        )

    @router.message(F.text)
    async def handle_text(message: Message, bot: Bot) -> None:
        """Format a text message and publish it to the configured target chat."""
        if not _is_allowed(message, settings):
            await message.answer("Доступ запрещён.")
            return
        if not message.text:
            return

        formatted_text = await _format_with_fallback(text_formatter, message.text)
        try:
            parts = split_telegram_text(
                formatted_text,
                limit=settings.telegram_text_limit,
                max_parts=settings.max_messages_per_text,
            )
        except TextSplitError as exc:
            logger.warning("Formatted text is too long: %s", exc)
            await message.answer(
                "После форматирования текст получился слишком длинным. "
                "Сократите исходное сообщение и отправьте заново."
            )
            return

        await _publish_parts(bot, settings.target_chat_id, parts)
        await message.answer("Текст опубликован.")

    @router.message(F.voice)
    async def handle_voice(message: Message, bot: Bot) -> None:
        """Amplify a voice message and publish it to the configured target chat."""
        if not _is_allowed(message, settings):
            await message.answer("Доступ запрещён.")
            return
        if message.voice is None:
            return

        try:
            settings.temp_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=settings.temp_dir) as tmp_dir:
                work_dir = Path(tmp_dir)
                source_path = work_dir / "source.ogg"
                output_path = work_dir / "amplified.ogg"
                await bot.download(message.voice.file_id, destination=source_path)
                processed_path = await voice_processor.amplify(
                    source_path=source_path,
                    output_path=output_path,
                )
                await bot.send_voice(
                    chat_id=settings.target_chat_id,
                    voice=FSInputFile(processed_path),
                )
        except VoiceProcessingError as exc:
            logger.exception("Voice processing failed: %s", exc)
            await message.answer("Не удалось обработать голосовое сообщение: ffmpeg вернул ошибку.")
            return

        await message.answer("Голосовое сообщение опубликовано.")

    return router


async def _format_with_fallback(formatter: TextFormatter, text: str) -> str:
    """Format text and fall back to local cleanup if the AI provider fails."""
    try:
        return await formatter.format(text)
    except Exception as exc:
        logger.exception("Text formatter failed, using local fallback: %s", exc)
        return await BasicTextFormatter().format(text)


async def _publish_parts(bot: Bot, chat_id: str, parts: list[str]) -> None:
    """Publish one or more text parts preserving their order."""
    for part in parts:
        await bot.send_message(chat_id=chat_id, text=part, disable_web_page_preview=True)


def _is_allowed(message: Message, settings: Settings) -> bool:
    """Check whether message author can publish through the bot."""
    if settings.allow_all_users:
        return True
    return message.from_user is not None and message.from_user.id in settings.allowed_user_ids
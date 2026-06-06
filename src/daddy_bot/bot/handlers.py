from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from daddy_bot.config import Settings
from daddy_bot.services.text_formatter import BasicTextFormatter, TextFormatter
from daddy_bot.services.voice_processor import VoiceProcessingError, VoiceProcessor
from daddy_bot.utils.telegram_text import TextSplitError, split_telegram_text

logger = logging.getLogger(__name__)
PUBLISH_CALLBACK_DATA = "draft:publish"
CLEAR_CALLBACK_DATA = "draft:clear"


def build_router(
    *,
    settings: Settings,
    text_formatter: TextFormatter,
    voice_processor: VoiceProcessor,
) -> Router:
    """Build message router with injected application services."""
    router = Router(name="publisher")
    drafts: dict[int, list[str]] = {}

    @router.message(CommandStart())
    async def start(message: Message) -> None:
        """Explain bot usage to an authorized user."""
        if not _is_allowed(message, settings):
            await message.answer(
                "Доступ запрещён. Добавьте ваш Telegram user id в ALLOWED_USER_IDS."
            )
            return
        await message.answer(
            "Отправьте одно или несколько текстовых сообщений. Я соберу их в черновик. "
            "Когда всё будет готово, нажмите «Опубликовать» - текст уйдёт в канал одним "
            "или максимум двумя красиво отформатированными сообщениями.\n\n"
            "Голосовое сообщение будет усилено по громкости и опубликовано отдельно."
        )

    @router.message(Command("cancel"))
    async def cancel_draft(message: Message) -> None:
        """Clear the current text draft."""
        if not _is_allowed(message, settings):
            await message.answer("Доступ запрещён.")
            return
        if message.from_user is None:
            return

        removed = drafts.pop(message.from_user.id, None)
        if removed:
            await message.answer("Черновик очищен.")
        else:
            await message.answer("Черновик уже пуст.")

    @router.message(F.text)
    async def handle_text(message: Message) -> None:
        """Add a text message to the current user's draft."""
        if not _is_allowed(message, settings):
            await message.answer("Доступ запрещён.")
            return
        if not message.text or not message.text.strip() or message.from_user is None:
            return

        drafts.setdefault(message.from_user.id, []).append(message.text.strip())
        draft_size = len(drafts[message.from_user.id])
        await message.answer(
            f"Добавил в черновик. Сообщений в черновике: {draft_size}.\n"
            "Отправьте ещё текст или нажмите «Опубликовать».",
            reply_markup=_draft_keyboard(),
        )

    @router.callback_query(F.data == PUBLISH_CALLBACK_DATA)
    async def publish_draft(callback: CallbackQuery, bot: Bot) -> None:
        """Format the accumulated draft and publish it to the configured target chat."""
        if not _is_allowed_user_id(callback.from_user.id, settings):
            await callback.answer("Доступ запрещён.", show_alert=True)
            return

        draft_messages = drafts.get(callback.from_user.id, [])
        if not draft_messages:
            await callback.answer("Черновик пуст.", show_alert=True)
            return

        await callback.answer("Публикую...")
        raw_text = _join_draft_messages(draft_messages)
        formatted_text = await _format_with_fallback(text_formatter, raw_text)
        try:
            parts = split_telegram_text(
                formatted_text,
                limit=settings.telegram_text_limit,
                max_parts=settings.max_messages_per_text,
            )
        except TextSplitError as exc:
            logger.warning("Formatted text is too long: %s", exc)
            await _reply_to_callback(
                callback,
                "После форматирования текст получился слишком длинным. "
                "Сократите черновик командой /cancel и соберите публикацию заново.",
            )
            return

        await _publish_parts(bot, settings.target_chat_id, parts)
        drafts.pop(callback.from_user.id, None)
        await _reply_to_callback(callback, "Текст опубликован. Черновик очищен.")

    @router.callback_query(F.data == CLEAR_CALLBACK_DATA)
    async def clear_draft(callback: CallbackQuery) -> None:
        """Clear the current user's draft from an inline button."""
        if not _is_allowed_user_id(callback.from_user.id, settings):
            await callback.answer("Доступ запрещён.", show_alert=True)
            return

        removed = drafts.pop(callback.from_user.id, None)
        await callback.answer("Черновик очищен." if removed else "Черновик уже пуст.")
        await _reply_to_callback(callback, "Черновик очищен." if removed else "Черновик уже пуст.")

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


def _draft_keyboard() -> InlineKeyboardMarkup:
    """Build inline actions for the current text draft."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Опубликовать",
                    callback_data=PUBLISH_CALLBACK_DATA,
                ),
                InlineKeyboardButton(
                    text="Очистить",
                    callback_data=CLEAR_CALLBACK_DATA,
                ),
            ]
        ]
    )


def _join_draft_messages(messages: list[str]) -> str:
    """Join separate user messages into one draft while preserving paragraph boundaries."""
    return "\n\n".join(message.strip() for message in messages if message.strip())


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
    if message.from_user is None:
        return False
    return _is_allowed_user_id(message.from_user.id, settings)


def _is_allowed_user_id(user_id: int, settings: Settings) -> bool:
    """Check whether a Telegram user id is allowed to publish through the bot."""
    if settings.allow_all_users:
        return True
    return user_id in settings.allowed_user_ids


async def _reply_to_callback(callback: CallbackQuery, text: str) -> None:
    """Reply in the chat where the inline callback was pressed."""
    if isinstance(callback.message, Message):
        await callback.message.answer(text)

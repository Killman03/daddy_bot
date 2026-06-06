from __future__ import annotations

import asyncio
import logging
import signal

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession

from daddy_bot.bot.handlers import build_router
from daddy_bot.config import Settings, get_settings
from daddy_bot.services.text_formatter import build_text_formatter
from daddy_bot.services.voice_processor import VoiceProcessor

logger = logging.getLogger(__name__)


def create_bot(settings: Settings) -> Bot:
    """Create aiogram Bot with optional proxy session."""
    session = AiohttpSession(proxy=settings.telegram_proxy_url)
    return Bot(
        token=settings.bot_token,
        session=session,
        default=DefaultBotProperties(parse_mode=None),
    )


def create_dispatcher(settings: Settings) -> Dispatcher:
    """Create dispatcher and register application routers."""
    dispatcher = Dispatcher()
    dispatcher.include_router(
        build_router(
            settings=settings,
            text_formatter=build_text_formatter(settings),
            voice_processor=VoiceProcessor(
                ffmpeg_binary=settings.ffmpeg_binary,
                volume_gain=settings.voice_volume_gain,
            ),
        )
    )
    return dispatcher


async def run_bot() -> None:
    """Run bot polling until process shutdown."""
    settings = get_settings()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if not settings.allow_all_users and not settings.allowed_user_ids:
        logger.warning("No allowed users configured. Bot will deny all publication attempts.")

    bot = create_bot(settings)
    dispatcher = create_dispatcher(settings)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            logger.debug("Signal handlers are not supported by this event loop.")

    polling_task = asyncio.create_task(
        dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())
    )
    await stop_event.wait()
    polling_task.cancel()
    await bot.session.close()


def main() -> None:
    """Console entrypoint."""
    asyncio.run(run_bot())

import asyncio
import logging
import sys
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import SimpleEventIsolation
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from bot.config import Settings
from bot.reminders import notify
from bot.storage import Store
from bot.telegram import COMMANDS, router


async def run():
    settings = Settings.load()
    store = Store(settings.database)
    dp = Dispatcher(events_isolation=SimpleEventIsolation())
    dp.include_router(router(store, settings))
    scheduler = AsyncIOScheduler(timezone=settings.zone)
    async with Bot(
        settings.token, default=DefaultBotProperties(link_preview_is_disabled=True)
    ) as bot:
        await bot.set_my_commands(COMMANDS)
        scheduler.add_job(
            notify,
            "interval",
            minutes=5,
            args=(bot, store, settings),
            next_run_time=datetime.now(settings.zone),
        )
        scheduler.start()
        try:
            await dp.start_polling(bot, close_bot_session=False)
        finally:
            scheduler.shutdown(wait=False)
            store.engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())

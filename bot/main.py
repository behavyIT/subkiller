import asyncio
import logging
import os
import sys
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))

from bot.reminders import check_reminders
from bot.storage import open_db
from bot.telegram import COMMANDS, router


async def run():
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Укажите BOT_TOKEN от @BotFather в файле .env")

    dp = Dispatcher(disable_fsm=True)
    dp.include_router(router)
    defaults = DefaultBotProperties(link_preview_is_disabled=True)
    async with Bot(token, default=defaults) as bot:
        await bot.set_my_commands(COMMANDS)
        db = open_db(os.getenv("DATABASE_PATH", ROOT / "subkiller.db"))
        task = asyncio.create_task(check_reminders(bot, db))
        try:
            await dp.start_polling(bot, db=db, close_bot_session=False)
        finally:
            task.cancel()
            db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())

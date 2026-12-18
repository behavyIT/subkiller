import asyncio
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram.exceptions import TelegramAPIError

from . import storage
from .billing import cost, next_payment

logger = logging.getLogger(__name__)
TIMEZONE = ZoneInfo(os.getenv("BOT_TIMEZONE", "Europe/Moscow"))
REMINDER_HOUR = int(os.getenv("REMINDER_HOUR", "9"))

if not 0 <= REMINDER_HOUR <= 23:
    raise SystemExit("Час напоминаний должен быть от 0 до 23")


def today():
    return datetime.now(TIMEZONE).date()


def should_remind(day, last_sent, today, lead):
    if day is None or day == last_sent:
        return False
    days_left = (day - today).days
    return 0 <= days_left <= lead


async def notify(bot, db, now):
    if now.hour < REMINDER_HOUR:
        return

    current_day = now.date()
    for sub in storage.subscriptions(db):
        payment = next_payment(sub, current_day)
        trial = sub["trial"]
        events = {}
        if should_remind(trial, sub["notified_trial"], current_day, sub["lead"]):
            events[trial] = "Конец пробного периода"
        if should_remind(payment, sub["notified_payment"], current_day, sub["lead"]):
            if payment in events:
                events[payment] += " и списание"
            else:
                events[payment] = "Списание"

        for day, title in events.items():
            text = f"{title} · {day:%d.%m.%Y}\n{sub['name']} · {cost(sub)}"
            if sub["unused"]:
                text += "\nВы отметили, что не пользуетесь подпиской. Проверьте автопродление."
            try:
                await bot.send_message(sub["owner"], text)
            except TelegramAPIError as error:
                logger.warning(
                    "Не доставлено напоминание %s: %s", sub["id"], type(error).__name__
                )
                continue
            storage.mark_sent(db, sub, day, payment)


async def check_reminders(bot, db):
    while True:
        try:
            await notify(bot, db, datetime.now(TIMEZONE))
        except Exception:
            logger.exception("Ошибка при проверке напоминаний")
        await asyncio.sleep(300)

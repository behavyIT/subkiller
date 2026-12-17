import logging
from datetime import datetime

from aiogram.exceptions import TelegramAPIError

from . import config
from .billing import cost, next_payment

logger = logging.getLogger(__name__)


def should_remind(day, last_sent, today, lead):
    if day is None or day == last_sent:
        return False
    days_left = (day - today).days
    return 0 <= days_left <= lead


def reminders(sub, today):
    payment = next_payment(sub, today)
    trial = sub.trial
    events = {}

    if should_remind(trial, sub.notified_trial, today, sub.lead):
        events[trial] = "Конец пробного периода"

    if should_remind(payment, sub.notified_payment, today, sub.lead):
        if payment in events:
            events[payment] += " и списание"
        else:
            events[payment] = "Списание"

    return events


async def notify(bot, store, now=None):
    if now is None:
        now = datetime.now(config.TIMEZONE)
    if now.hour < config.REMINDER_HOUR:
        return

    today = now.date()
    for sub in store.subscriptions():
        for day, title in reminders(sub, today).items():
            text = f"{title} · {day:%d.%m.%Y}\n{sub.name} · {cost(sub)}"
            if sub.unused:
                text += "\nВы отметили, что не пользуетесь подпиской. Проверьте автопродление."
            try:
                await bot.send_message(sub.owner, text)
            except TelegramAPIError as error:
                logger.warning(
                    "Не доставлено напоминание %s (%s)", sub.id, type(error).__name__
                )
                continue

            store.mark_sent(
                sub.id,
                day,
                payment=day == next_payment(sub, today),
                trial=day == sub.trial,
            )

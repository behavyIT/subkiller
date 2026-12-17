import asyncio
from datetime import date, datetime
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import SendMessage

from bot.billing import money, next_payment, totals
from bot.recognition import extract, parse_date, parse_price
from bot.reminders import notify
from bot.storage import Store, Subscription

DAY = date(2027, 1, 31)
SUB = {
    "name": "Netflix",
    "currency": "EUR",
    "cents": 999,
    "period": "month",
    "category": "Видео",
    "first": DAY,
    "trial": DAY,
    "lead": 3,
}


@pytest.mark.parametrize(
    ("first", "period", "today", "expected"),
    [
        (DAY, "month", date(2027, 2, 1), date(2027, 2, 28)),
        (DAY, "month", date(2027, 3, 1), date(2027, 3, 31)),
        (DAY, "month", DAY, DAY),
        (DAY, "quarter", date(2027, 4, 1), date(2027, 4, 30)),
        (DAY, "week", date(2027, 2, 8), date(2027, 2, 14)),
        (date(2024, 2, 29), "year", date(2027, 3, 1), date(2028, 2, 29)),
    ],
)
def test_calendar(first, period, today, expected):
    assert next_payment(Subscription(first=first, period=period), today) == expected


def test_forecast():
    a = Subscription(**SUB, unused=True)
    b = Subscription(**(SUB | {"period": "year", "cents": 12000, "currency": "USD"}))
    c = Subscription(**(SUB | {"period": "week", "cents": 100, "category": "Софт"}))
    values = totals([a, b, c])
    assert values["EUR"]["categories"] == {"Видео": 11988, "Софт": 5200}
    assert money(values["EUR"]["unused"] / 12) == "9,99"
    assert values["USD"]["total"] == 12000
    assert values["EUR"]["total"] == 17188


def test_access_and_stale_buttons(store):
    row = store.add(70, **SUB)
    assert store.change(90, row.id, "delete") is None
    assert not store.subscriptions(90)
    assert store.change(70, row.id, "unused").unused
    assert not store.change(70, row.id, "used").unused
    store.change(70, row.id, "delete")
    assert store.add(70, **SUB).id != row.id


def test_reminders_after_restart(store, settings):
    store.add(70, **SUB)
    bot = AsyncMock()

    def tick(month, day, hour=10, db=store):
        asyncio.run(notify(bot, db, settings, datetime(2027, month, day, hour)))

    tick(1, 27)
    tick(1, 28, 8)
    bot.send_message.assert_not_called()
    tick(1, 28)
    assert "пробного" in bot.send_message.call_args.args[1]
    restarted = Store(settings.database)
    tick(1, 29, db=restarted)
    tick(1, 31, db=restarted)
    bot.send_message.assert_awaited_once()
    tick(2, 26, db=restarted)
    assert bot.send_message.await_count == 2
    assert "пробного" not in bot.send_message.call_args.args[1]
    restarted.engine.dispose()


def test_retry_failure(store, settings):
    store.add(1, **(SUB | {"trial": date(2027, 1, 24)}))
    bot = AsyncMock()
    bot.send_message.side_effect = [
        TelegramNetworkError(method=SendMessage(chat_id=1, text="x"), message="x"),
        None,
        None,
    ]
    for day in (22, 23, 29):
        asyncio.run(notify(bot, store, settings, datetime(2027, 1, day, 10)))
    row = store.subscriptions(1)[0]
    assert row.notified_trial == row.trial
    assert row.notified_payment == row.first


@pytest.mark.parametrize("price", ["-1", "0", "nan", "9.999", "99EUR", "1e9", ""])
def test_price(price):
    with pytest.raises(ValueError):
        parse_price(price)


def test_extract():
    assert extract("Подписка Netflix 1 199,50 ₽ в месяц. Списание 31.01.2027", DAY) == {
        "name": "Netflix",
        "category": "Видео",
        "cents": 119950,
        "currency": "RUB",
        "period": "month",
        "first": DAY,
    }
    draft = extract(
        "Spotify $9.90 monthly. Trial ends 2027-02-01. Next payment 2027-02-03", DAY
    )
    assert draft["cents"] == 990
    assert draft["trial"] == date(2027, 2, 1)
    assert draft["first"] == date(2027, 2, 3)
    assert "first" not in extract("Spotify EUR 12.99 01.01.2027", DAY)
    with pytest.raises(ValueError):
        parse_date("31.02.2027", DAY)


@pytest.mark.parametrize(
    ("text", "cents", "currency"),
    [
        ("Spotify 399 рублей", 39900, "RUB"),
        ("Netflix $1,299.50", 129950, "USD"),
        ("Netflix €1.299,99", 129999, "EUR"),
        ("Списание 12.02.2027 USD 20", 2000, "USD"),
    ],
)
def test_payment_text(text, cents, currency):
    draft = extract(text, DAY)
    assert draft["cents"] == cents
    assert draft["currency"] == currency

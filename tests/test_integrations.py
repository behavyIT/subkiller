import asyncio
from dataclasses import replace
from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock

from aiogram import Bot, Dispatcher
from aiogram.types import Update

from bot.main import run
from bot.telegram import router


def test_scheduled_startup(store, settings, monkeypatch, caplog):
    settings = replace(settings, hour=0)
    store.add(
        13,
        name="Test",
        cents=500,
        category="Видео",
        first=settings.today(),
        currency="EUR",
        lead=1,
        period="month",
    )
    delivered = asyncio.Event()

    async def send(owner, text):
        assert owner == 13 and "Test" in text
        delivered.set()

    async def poll(*args, **kwargs):
        await asyncio.wait_for(delivered.wait(), timeout=3)

    commands = AsyncMock()
    monkeypatch.setattr("bot.main.Settings.load", lambda: settings)
    monkeypatch.setattr(Bot, "set_my_commands", commands)
    monkeypatch.setattr(Bot, "send_message", AsyncMock(side_effect=send))
    monkeypatch.setattr(Dispatcher, "start_polling", poll)
    asyncio.run(run())
    commands.assert_awaited_once()
    assert [cmd.command for cmd in commands.await_args.args[0]] == [
        "start",
        "add",
        "list",
        "total",
        "convert",
        "remove",
        "cancel",
    ]
    assert store.subscriptions(13)[0].notified_payment == settings.today()
    assert "Error running job" not in caplog.text


def test_telegram(store, settings, monkeypatch):
    sent = []

    def fake_rates(today):
        return date(2026, 12, 17), {"EUR": Decimal(90), "RUB": Decimal(1)}

    monkeypatch.setattr("bot.telegram.daily_rates", fake_rates)

    class FakeBot(Bot):
        async def __call__(self, method, **kwargs):
            sent.append(method)
            return True

    async def simulate():
        dp = Dispatcher()
        dp.include_router(router(store, settings))
        bot = FakeBot(settings.token)
        user = {"id": 13, "is_bot": False, "first_name": "Тест"}

        async def feed(text, data=None, chat="private", **attachments):
            message = {
                "message_id": 1,
                "date": 100,
                "chat": {"id": 13, "type": chat},
                "from": user,
                "text": text,
                **attachments,
            }
            payload = (
                {"message": message}
                if not data
                else {
                    "callback_query": {
                        "id": "a",
                        "from": user,
                        "message": message,
                        "chat_instance": "a",
                        "data": data,
                    }
                }
            )
            await dp.feed_update(bot, Update(update_id=1, **payload))
            return sent[-1].text if sent else ""

        await feed("/start", chat="group")
        assert not sent
        assert "/add" in await feed("/start")
        await feed("/add")
        await feed("Проба")
        assert "цену" in await feed("-1")
        for value in (
            "12,49",
            "eur",
            "Месяц",
            "15.01.2090",
            "В день списания",
            "Видео",
            "2",
        ):
            text = await feed(value)
        assert "Проверьте" in text
        await feed("Цена")
        await feed("10,50")
        assert "добавлена" in await feed("Сохранить")
        assert "126,00" in await feed("/total")
        converted = await feed("/convert")
        assert "945,00 / 11 340,00" in converted
        assert "Курс ЦБ РФ на 17.12.2026" in converted
        assert "Нет курса" in await feed("/convert XYZ")
        assert "трёх латинских букв" in await feed("/convert 12")
        assert "Проба" in await feed("/list")
        assert "Не пользуюсь" in await feed("subscriptions", "unused:1:0")
        assert store.subscriptions(13)[0].unused
        await feed("/remove")
        assert "продолжатся" in await feed("subscriptions", "ask:1:0")
        assert store.subscriptions(13)[0].name == "Проба"
        await feed("confirm", "delete:1:0")
        assert not store.subscriptions(13)
        reply = await feed(
            None,
            photo=[
                {
                    "file_id": "test",
                    "file_unique_id": "test",
                    "width": 100,
                    "height": 100,
                }
            ],
            caption="Netflix 499 ₽ в месяц. Списание 21.01.2090",
        )
        assert "текстом" in reply
        assert not store.subscriptions(13)
        await feed("Netflix 499 ₽ в месяц. Списание 21.01.2090")
        await feed("Нет")
        await feed("1")
        await feed("Сохранить")
        assert store.subscriptions(13)[0].name == "Netflix"
        assert "EUR ·" in await feed("/convert eur")
        assert store.subscriptions(13)[0].currency == "RUB"
        await feed("/add")
        await feed("/cancel")
        assert len(store.subscriptions(13)) == 1
        await bot.session.close()

    asyncio.run(simulate())

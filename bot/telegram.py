from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    ReplyKeyboardRemove,
)

from . import storage
from .billing import details, next_payment, report, totals
from .form import advance, currency, drafts, prompt
from .rates import daily_rates
from .recognition import extract
from .reminders import REMINDER_HOUR, TIMEZONE, today

COMMANDS = [
    BotCommand(command="start", description="Как пользоваться ботом"),
    BotCommand(command="add", description="Добавить подписку"),
    BotCommand(command="list", description="Подписки и отметки об использовании"),
    BotCommand(command="total", description="Расходы по категориям"),
    BotCommand(command="convert", description="Общая сумма в рублях или другой валюте"),
    BotCommand(command="remove", description="Удалить запись"),
    BotCommand(command="cancel", description="Отменить ввод"),
]
HELP = """/add — добавить подписку вручную
/list — посмотреть подписки и отметить «Не пользуюсь»
/total — расходы по категориям за месяц и год
/convert — общие расходы в рублях
/convert EUR — общие расходы в евро
/remove — удалить запись из бота
/cancel — отменить ввод

Можно отправить текст уведомления о платеже или переслать текст письма. Скройте номера карт и другие личные данные. Проверьте предложенные поля перед сохранением.

Бот напоминает о платежах. Отменять подписку нужно в самом сервисе."""
PAGE_SIZE = 6


def button(label, data):
    return InlineKeyboardButton(text=label, callback_data=data)


def subscription_buttons(sub, number, page, mode):
    row = []
    if mode == "list":
        if sub["unused"]:
            row.append(button(f"{number} · Пользуюсь", f"used:{sub['id']}:{page}"))
        else:
            row.append(button(f"{number} · Не пользуюсь", f"unused:{sub['id']}:{page}"))
    row.append(button(f"{number} · Удалить", f"ask:{sub['id']}:{page}"))
    return row


def listing(db, owner, today, mode="list", page=0):
    subs = sorted(
        storage.subscriptions(db, owner), key=lambda s: next_payment(s, today)
    )
    if not subs:
        return "Подписок пока нет. Добавьте первую через /add.", None
    last = (len(subs) - 1) // PAGE_SIZE
    page = min(page, last)
    start = page * PAGE_SIZE
    title = "Выберите запись для удаления" if mode == "remove" else "Мои подписки"
    lines = [f"{title} · {len(subs)}"]
    rows = []
    page_items = subs[start : start + PAGE_SIZE]
    for i, sub in enumerate(page_items, start + 1):
        lines.append(f"{i}. {details(sub, today)}\nНапоминание за {sub['lead']} дн.")
        rows.append(subscription_buttons(sub, i, page, mode))

    arrows = []
    if page > 0:
        arrows.append(button("← Назад", f"{mode}:0:{page - 1}"))
    if page < last:
        arrows.append(button("Далее →", f"{mode}:0:{page + 1}"))
    if arrows:
        rows.append(arrows)
    return "\n\n".join(lines), InlineKeyboardMarkup(inline_keyboard=rows)


async def confirm_delete(message, name, ident, page):
    row = [
        button("Удалить запись", f"delete:{ident}:{page}"),
        button("Назад", f"list:0:{page}"),
    ]
    await message.edit_text(
        f"Удалить «{name}» из бота? Платежи в самом сервисе продолжатся.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[row]),
    )


router = Router()
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


@router.message(Command("start", "help", "cancel"))
async def welcome(message: Message, command: CommandObject):
    drafts.pop(message.chat.id, None)
    if command.command == "cancel":
        text = "Ввод отменён."
    else:
        text = HELP + f"\n\nНапоминания с {REMINDER_HOUR:02}:00 · {TIMEZONE}."
    await message.answer(text, reply_markup=ReplyKeyboardRemove())


@router.message(Command("add"))
async def add(message: Message):
    await prompt(message, {})


@router.message(Command("list", "remove"))
async def show(message: Message, command: CommandObject, db):
    text, keys = listing(db, message.chat.id, today(), command.command)
    await message.answer(text, reply_markup=keys)


@router.callback_query()
async def action(callback: CallbackQuery, db):
    parts = (callback.data or "").split(":")
    if len(parts) != 3 or not parts[1].isdecimal() or not parts[2].isdecimal():
        await callback.answer("Неизвестная кнопка.")
        return
    mode, ident, page = parts
    if (
        mode not in ("list", "remove", "ask", "delete", "used", "unused")
        or len(ident) > 18
    ):
        await callback.answer("Неизвестная кнопка.")
        return

    owner = callback.from_user.id
    if mode not in ("list", "remove"):
        name = storage.change(db, owner, int(ident), mode)
        if name is None:
            await callback.answer("Запись не найдена.")
            return
        if mode == "ask":
            await callback.answer()
            await confirm_delete(callback.message, name, ident, page)
            return
        mode = "list"

    text, keys = listing(db, owner, today(), mode, int(page))
    await callback.answer()
    if callback.message.text != text or callback.message.reply_markup != keys:
        await callback.message.edit_text(text, reply_markup=keys)


@router.message(Command("total", "convert"))
async def summary(message: Message, command: CommandObject, db):
    subs = storage.subscriptions(db, message.chat.id)
    if not subs:
        await message.answer("Сначала добавьте подписку через /add.")
        return

    note = "Прогноз после пробных периодов. Недельные платежи считаются 52 раза в год."
    if command.command == "convert":
        try:
            target = currency((command.args or "RUB").strip())
            day, rates = await daily_rates(today())
            groups = totals(subs, target, rates)
        except ValueError as error:
            await message.answer(str(error))
            return
        note += f"\nКурс ЦБ РФ на {day:%d.%m.%Y}."
    else:
        groups = totals(subs)

    for unit, group in groups.items():
        await message.answer(report(unit, group) + "\n\n" + note)


@router.message()
async def handle_text(message: Message, db):
    if not message.text:
        await message.answer(
            "Пришлите ответ текстом. Для ручного добавления используйте /add."
        )
    elif message.text.startswith("/"):
        await message.answer("Список команд — /start.")
    elif message.chat.id in drafts:
        await advance(message, db)
    else:
        draft = extract(message.text, today())
        if not draft:
            await message.answer(
                "Не нашёл данных подписки. Пришлите уведомление или выберите /add."
            )
            return
        await prompt(message, draft, notice="Нашёл данные подписки. Проверьте их.\n\n")

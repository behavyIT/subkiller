from aiogram.fsm.state import State, StatesGroup
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove

from . import config
from .billing import CATEGORIES, PERIODS, details
from .recognition import parse_date, parse_price
from .storage import Subscription

FIELDS = {
    "name": "Сервис",
    "cents": "Цена",
    "currency": "Валюта",
    "period": "Период",
    "first": "Списание",
    "trial": "Пробный период",
    "category": "Категория",
    "lead": "Напоминание",
}
PROMPTS = {
    "name": "Как называется сервис?",
    "cents": "Сколько стоит один платёж после пробного периода? Например 299,90.",
    "currency": "Выберите валюту или введите трёхбуквенный код, например KZT.",
    "period": "Как часто списывается эта сумма?",
    "first": "Когда следующее списание? Введите ДД.ММ.ГГГГ.",
    "trial": "Когда закончится пробный период? Введите ДД.ММ.ГГГГ или выберите вариант ниже.",
    "category": "К какой категории относится подписка?",
    "lead": "За сколько дней до списания и окончания пробного периода напомнить?",
}
CHOICES = {
    "currency": ["RUB", "EUR", "USD", "GBP", "KZT", "BYN"],
    "period": list(PERIODS.values()),
    "trial": ["Нет", "В день списания"],
    "category": CATEGORIES,
    "lead": ["1", "2", "3"],
}
SAVE = "Сохранить"
CANCEL = "Отмена"


class Form(StatesGroup):
    active = State()


def keyboard(options, width=2):
    rows = []
    for i in range(0, len(options), width):
        labels = options[i : i + width]
        rows.append([KeyboardButton(text=label) for label in labels])
    rows.append([KeyboardButton(text=CANCEL)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def currency(text):
    if not (text.isascii() and text.isalpha() and len(text) == 3):
        raise ValueError("Введите код из трёх латинских букв, например EUR.")
    return text.upper()


def validate(field, text, draft, today):
    if field == "name":
        if not 1 <= len(text) <= 64 or not text.isprintable():
            raise ValueError(
                "Название должно занимать одну строку, от 1 до 64 символов."
            )
        return text
    if field == "cents":
        return parse_price(text)
    if field == "currency":
        return currency(text)
    if field == "first":
        return parse_date(text, today)
    if field == "trial":
        if text.lower() == "нет":
            return None
        if text == "В день списания":
            return draft["first"]
        value = parse_date(text, today)
        if value > draft["first"]:
            raise ValueError(
                "Пробный период должен закончиться не позже первого платежа."
            )
        return value
    if field == "lead" and text in CHOICES["lead"]:
        return int(text)
    if field == "period":
        for key, label in PERIODS.items():
            if label.lower() == text.lower():
                return key
    if field == "category":
        for category in CATEGORIES:
            if category.lower() == text.lower():
                return category
    raise ValueError("Выберите вариант на клавиатуре.")


async def prompt(message, state, draft, today, field=None):
    if draft.get("trial") and draft.get("first") and draft["trial"] > draft["first"]:
        del draft["trial"]
    if field is None:
        for key in FIELDS:
            if key not in draft:
                field = key
                break
    await state.set_state(Form.active)
    await state.set_data({"draft": draft, "field": field})
    if field:
        options = CHOICES.get(field, [])
        if field == "first" and draft.get("trial"):
            options = [draft["trial"].strftime("%d.%m.%Y")]
        width = 3 if field in ("currency", "lead") else 2
        await message.answer(PROMPTS[field], reply_markup=keyboard(options, width))
    else:
        text = details(Subscription(**draft), today)
        await message.answer(
            f"Проверьте подписку\n\n{text}\nНапоминание за {draft['lead']} дн.\n\n"
            "Сохраните или выберите поле для исправления.",
            reply_markup=keyboard([SAVE, *FIELDS.values()]),
        )


async def advance(message, state, store):
    data = await state.get_data()
    draft, field = data["draft"], data["field"]
    text = (message.text or "").strip()
    today = config.today()
    if text == CANCEL:
        await state.clear()
        await message.answer("Добавление отменено.", reply_markup=ReplyKeyboardRemove())
        return
    if field:
        try:
            draft[field] = validate(field, text, draft, today)
        except ValueError as exc:
            await message.answer(str(exc))
            return
    elif text == SAVE:
        for key in ("first", "trial"):
            if draft[key] and draft[key] < today:
                await message.answer("Дата уже прошла. Обновите её перед сохранением.")
                await prompt(message, state, draft, today, key)
                return
        store.add(message.chat.id, **draft)
        await state.clear()
        await message.answer(
            f"Подписка «{draft['name']}» добавлена. Все подписки — /list.",
            reply_markup=ReplyKeyboardRemove(),
        )
        return
    else:
        for key, label in FIELDS.items():
            if text == label:
                await prompt(message, state, draft, today, key)
                return
        await message.answer("Нажмите «Сохранить» или выберите поле на клавиатуре.")
        return
    await prompt(message, state, draft, today)

import re
from datetime import datetime
from decimal import Decimal

SERVICES = {
    "Видео": (
        "Netflix",
        "YouTube Premium",
        "Disney+",
        "HBO Max",
        "Prime Video",
        "Кинопоиск",
        "Иви",
    ),
    "Музыка": ("Spotify", "Apple Music", "Deezer", "Яндекс Плюс", "Яндекс Музыка"),
    "AI-сервисы": (
        "ChatGPT Plus",
        "ChatGPT",
        "OpenAI",
        "Claude Pro",
        "Midjourney",
        "GitHub Copilot",
    ),
    "Облако": ("iCloud+", "iCloud", "Google One", "Dropbox"),
    "Игры": ("Xbox Game Pass", "PlayStation Plus", "Nintendo Online"),
    "Обучение": ("Duolingo Super", "Duolingo", "Coursera Plus", "Coursera"),
    "Соцсети": ("Telegram Premium", "Discord Nitro"),
    "Софт": ("Adobe CC", "Microsoft 365", "Notion Plus"),
    "Спорт": ("Спортзал", "Strava"),
    "Доставка": ("Bolt Food+", "Wolt+"),
}
ALIASES = {
    "₽": "RUB",
    "руб": "RUB",
    "руб.": "RUB",
    "р.": "RUB",
    "€": "EUR",
    "$": "USD",
    "£": "GBP",
    "₸": "KZT",
    "₴": "UAH",
    "₺": "TRY",
}
CODES = "RUB|USD|EUR|GBP|KZT|UAH|TRY|BYN|AMD|GEL|CNY|PLN|CAD|CHF|INR|JPY|AED|AUD"
CURRENCY = rf"[₽€$£₸₴₺]|\b(рублей|рубля|рубль|руб|{CODES})(?![a-zа-я])|\bр\."
NUMBER = r"\d+(?:[ ,\.]\d{3})*(?:[.,]\d{1,2})?"
DATE = r"\b(?:\d{4}-\d\d?-\d\d?|\d\d?[./]\d\d?[./]\d{4})\b"

PERIOD_HINTS = {
    "quarter": r"квартал|quarter|3 мес",
    "year": r"годов|ежегод|в год|/год|year|annual",
    "month": r"месяц|ежемес|/мес|month",
    "week": r"недел|week",
}


def parse_price(text):
    raw = text.strip().replace(" ", "").replace("\xa0", "").replace(",", ".")
    if not re.fullmatch(r"\d{1,9}(?:\.\d{1,2})?", raw) or Decimal(raw) <= 0:
        raise ValueError("Введите положительную цену до 9 цифр, например 299,90.")
    return int(Decimal(raw) * 100)


def parse_date(text, today):
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            value = datetime.strptime(text, fmt).date()
        except ValueError:
            continue
        if today <= value and value.year < 9999:
            return value
    raise ValueError("Укажите сегодняшнюю или будущую дату в формате ДД.ММ.ГГГГ.")


def service(text):
    for category, names in SERVICES.items():
        for name in names:
            if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.IGNORECASE):
                return {"name": name, "category": category}
    match = re.search(
        r"(?:сервис|подписка на|merchant|service|subscription to)[: ]+\s*([^\n,;:]{2,45})",
        text,
        re.IGNORECASE,
    )
    if match and match[1].strip():
        return {"name": match[1].strip()}
    return {}


def find_price(text):
    text = re.sub(DATE, " ", text)
    for match in re.finditer(CURRENCY, text, re.IGNORECASE):
        unit = match.group().lower()
        if unit.startswith("руб"):
            unit = "руб"
        currency = ALIASES.get(unit, unit.upper())

        before = text[: match.start()].rstrip()
        after = text[match.end() :].lstrip()
        number = re.search(rf"(?<![\d.,]){NUMBER}$", before)
        if not number:
            number = re.match(NUMBER, after)
        if not number:
            continue

        price = re.sub(r"[., ](?=\d{3}(?:\D|$))", "", number.group())
        try:
            cents = parse_price(price)
        except ValueError:
            continue
        return {"cents": cents, "currency": currency}
    return {}


def find_dates(text, today):
    dates = {}
    previous_end = 0
    for match in re.finditer(DATE, text):
        hint = text[previous_end : match.start()].lower()[-55:]
        previous_end = match.end()
        try:
            day = parse_date(match.group(), today)
        except ValueError:
            continue

        if re.search("trial|пробн|бесплатн", hint):
            dates["trial"] = day
        elif day > today or re.search("списан|следующ|next|renew|due", hint):
            dates["first"] = day

    if "first" in dates and "trial" in dates and dates["first"] < dates["trial"]:
        del dates["first"]
    return dates


def extract(text, today):
    text = text.replace("\xa0", " ").replace("\u202f", " ")
    draft = service(text)
    draft.update(find_price(text))
    draft.update(find_dates(text, today))
    for key, pattern in PERIOD_HINTS.items():
        if re.search(pattern, text, re.IGNORECASE):
            draft["period"] = key
            break
    return draft

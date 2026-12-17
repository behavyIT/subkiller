from datetime import datetime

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

CODES = "RUB USD EUR GBP KZT UAH TRY BYN AMD GEL CNY PLN CAD CHF INR JPY AED AUD"
SYMBOLS = {
    "₽": "RUB",
    "€": "EUR",
    "$": "USD",
    "£": "GBP",
    "₸": "KZT",
    "₴": "UAH",
    "₺": "TRY",
}
PERIOD_HINTS = {
    "quarter": ("квартал", "quarter", "3 мес"),
    "year": ("годов", "ежегод", "в год", "/год", "year", "annual"),
    "month": ("месяц", "ежемес", "/мес", "month"),
    "week": ("недел", "week"),
}


def parse_price(text):
    number = "".join(text.split()).replace(",", ".")
    whole, dot, fraction = number.partition(".")
    if not whole.isdecimal() or len(whole) > 9:
        raise ValueError("Введите цену до 9 цифр, например 299,90.")
    if dot and (not fraction.isdecimal() or len(fraction) > 2):
        raise ValueError("Укажите цену с одной или двумя цифрами после запятой.")
    cents = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if cents == 0:
        raise ValueError("Введите положительную цену.")
    return cents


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
    words = " " + text.lower() + " "
    for mark in '.,:;()«»"!?' + "".join(SYMBOLS):
        words = words.replace(mark, " ")
    for category, names in SERVICES.items():
        for name in names:
            if " " + name.lower() + " " in words:
                return {"name": name, "category": category}

    prefixes = ("сервис:", "подписка на ", "merchant:", "service:", "subscription to ")
    for prefix in prefixes:
        start = text.lower().find(prefix)
        if start == -1:
            continue
        parts = []
        for word in text[start + len(prefix) :].split():
            if (
                word.upper() in CODES.split()
                or word[0].isdecimal()
                or word[0] in SYMBOLS
            ):
                break
            parts.append(word)
            if word.endswith((",", ";", ":")):
                break
        name = " ".join(parts).strip(" —-,:;")
        if 1 < len(name) <= 45:
            return {"name": name}
    return {}


def price_words(text):
    for symbol, code in SYMBOLS.items():
        text = text.replace(symbol, " " + code + " ")

    line = ""
    previous = ""
    for char in text.upper().replace(":", " "):
        if previous.isalpha() and char.isdecimal():
            line += " "
        if previous.isdecimal() and char.isalpha():
            line += " "
        line += char
        previous = char

    words = []
    for word in line.split():
        word = word.strip(".,;:()")
        if word.count("/") == 1:
            word = word.split("/")[0].rstrip(".")
        whole = word.replace(",", ".").split(".")[0]
        if words and words[-1].isdecimal() and len(whole) == 3 and whole.isdecimal():
            words[-1] += word
        else:
            words.append(word)
    return words


def price_number(number):
    parts = number.replace(",", ".").split(".")
    fraction = ""
    if len(parts) > 1 and len(parts[-1]) <= 2:
        fraction = "." + parts.pop()
    for part in parts[1:]:
        if len(part) != 3:
            raise ValueError
    return parse_price("".join(parts) + fraction)


def find_price(text):
    words = price_words(text)
    for i, code in enumerate(words):
        if code in ("РУБ", "РУБЛЕЙ", "РУБЛЯ", "РУБЛЬ", "Р"):
            code = "RUB"
        if code not in CODES.split():
            continue

        before = words[i - 1] if i > 0 else ""
        after = words[i + 1] if i + 1 < len(words) else ""
        for number in (before, after):
            try:
                cents = price_number(number)
            except ValueError:
                continue
            return {"cents": cents, "currency": code}
    return {}


def find_dates(text, today):
    dates = {}
    hint = ""
    for word in text.lower().replace(":", " ").split():
        word = word.strip(".,;:()")
        if not word or not word[0].isdecimal():
            hint += " " + word
            continue
        try:
            day = parse_date(word, today)
        except ValueError:
            continue
        if "trial" in hint or "пробн" in hint or "бесплатн" in hint:
            dates["trial"] = day
        elif day > today or any(
            key in hint for key in ("списан", "следующ", "next", "renew", "due")
        ):
            dates["first"] = day
        hint = ""
    if "first" in dates and "trial" in dates and dates["first"] < dates["trial"]:
        del dates["first"]
    return dates


def extract(text, today):
    text = " ".join(text.split())
    draft = service(text)
    text = text.lower()
    if "name" in draft:
        text = text.replace(draft["name"].lower(), " ")
    draft.update(find_price(text))
    draft.update(find_dates(text, today))
    for period, hints in PERIOD_HINTS.items():
        if any(hint in text for hint in hints):
            draft["period"] = period
            break
    return draft

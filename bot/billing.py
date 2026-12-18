import calendar
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

PERIODS = {"week": "Неделя", "month": "Месяц", "quarter": "Квартал", "year": "Год"}
MULTIPLIER = {"week": 52, "month": 12, "quarter": 4, "year": 1}
CATEGORIES = (
    "Видео",
    "Музыка",
    "AI-сервисы",
    "Облако",
    "Игры",
    "Обучение",
    "Соцсети",
    "Софт",
    "Спорт",
    "Доставка",
    "Другое",
)


def next_payment(sub, today):
    payment = sub["first"]
    if sub["period"] == "week":
        while payment < today:
            payment += timedelta(weeks=1)
        return payment

    months = {"month": 1, "quarter": 3, "year": 12}
    while payment < today:
        year = payment.year
        month = payment.month + months[sub["period"]]
        if month > 12:
            month -= 12
            year += 1
        last_day = calendar.monthrange(year, month)[1]
        day = min(sub["first"].day, last_day)
        payment = date(year, month, day)
    return payment


def money(cents):
    value = (Decimal(cents) / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def cost(sub):
    return f"{money(sub['cents'])} {sub['currency']} · {PERIODS[sub['period']].lower()}"


def details(sub, today):
    lines = [
        sub["name"] + (" · Не пользуюсь" if sub.get("unused") else ""),
        f"{cost(sub)} · {sub['category']}",
        f"Списание {next_payment(sub, today):%d.%m.%Y}",
    ]
    if sub["trial"] and sub["trial"] >= today:
        lines.append(f"Пробный период до {sub['trial']:%d.%m.%Y}")
    return "\n".join(lines)


def totals(subs, target=None, rates=None):
    result = {}
    for sub in subs:
        annual_cost = Decimal(sub["cents"]) * MULTIPLIER[sub["period"]]
        unit = sub["currency"]
        if target and target != unit:
            if not rates or unit not in rates or target not in rates:
                raise ValueError(
                    f"Нет курса для пары {unit} → {target}. Посмотрите суммы через /total."
                )
            annual_cost = annual_cost * rates[unit] / rates[target]
            unit = target

        if unit not in result:
            result[unit] = {"total": 0, "unused": 0, "categories": {}}

        group = result[unit]
        group["total"] += annual_cost
        if sub["unused"]:
            group["unused"] += annual_cost

        categories = group["categories"]
        name = sub["category"]
        categories[name] = categories.get(name, 0) + annual_cost
    return result


def monthly_and_yearly(amount):
    return f"{money(amount / 12)} / {money(amount)}"


def report(unit, group):
    lines = [
        f"{unit} · в месяц / в год",
        f"Всего  {monthly_and_yearly(group['total'])}",
    ]
    categories = group["categories"]
    for name in sorted(categories, key=categories.get, reverse=True):
        lines.append(f"• {name}  {monthly_and_yearly(categories[name])}")
    if group["unused"]:
        lines.append(f"Из них не используете  {monthly_and_yearly(group['unused'])}")
    return "\n".join(lines)

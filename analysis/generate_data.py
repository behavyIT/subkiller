import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
N = 600


CATALOG = [
    ("Netflix", "Видео", 12.99, 9),
    ("YouTube Premium", "Видео", 11.99, 6),
    ("Disney+", "Видео", 9.99, 4),
    ("HBO Max", "Видео", 9.99, 3),
    ("Prime Video", "Видео", 5.99, 4),
    ("Spotify", "Музыка", 10.99, 10),
    ("Apple Music", "Музыка", 10.99, 3),
    ("Deezer", "Музыка", 10.99, 1),
    ("ChatGPT Plus", "AI-сервисы", 20.00, 7),
    ("Claude Pro", "AI-сервисы", 18.00, 3),
    ("Midjourney", "AI-сервисы", 10.00, 1),
    ("GitHub Copilot", "AI-сервисы", 10.00, 2),
    ("iCloud+", "Облако", 2.99, 8),
    ("Google One", "Облако", 1.99, 5),
    ("Dropbox", "Облако", 11.99, 1),
    ("Xbox Game Pass", "Игры", 14.99, 3),
    ("PlayStation Plus", "Игры", 8.99, 3),
    ("Nintendo Online", "Игры", 3.99, 1),
    ("Duolingo Super", "Обучение", 12.99, 4),
    ("Coursera Plus", "Обучение", 49.00, 1),
    ("Telegram Premium", "Соцсети", 4.99, 5),
    ("Discord Nitro", "Соцсети", 9.99, 3),
    ("Adobe CC", "Софт", 24.99, 2),
    ("Microsoft 365", "Софт", 7.00, 4),
    ("Notion Plus", "Софт", 9.50, 2),
    ("Спортзал", "Спорт", 35.00, 4),
    ("Strava", "Спорт", 7.99, 1),
    ("Bolt Food+", "Доставка", 5.99, 2),
    ("Wolt+", "Доставка", 7.99, 2),
]
weights = [weight for name, category, price, weight in CATALOG]
popularity = np.array(weights) / sum(weights)

UNUSED_P = {
    "Обучение": 0.42,
    "Спорт": 0.38,
    "Видео": 0.22,
    "AI-сервисы": 0.18,
    "Игры": 0.20,
    "Софт": 0.15,
    "Доставка": 0.25,
    "Соцсети": 0.12,
    "Музыка": 0.06,
    "Облако": 0.04,
}

respondents, subs_rows = [], []

for rid in range(1, N + 1):
    group = rng.choice(["Студент", "Работающий"], p=[0.65, 0.35])
    if group == "Студент":
        age = int(rng.integers(18, 24))
        average_count = 5
    else:
        age = int(rng.integers(22, 36))
        average_count = 7

    n_subs = int(np.clip(rng.poisson(average_count), 1, 15))
    chosen = rng.choice(len(CATALOG), size=n_subs, replace=False, p=popularity)

    actual = 0.0
    unused_count, unused_cost = 0, 0.0
    for index in chosen:
        name, category, price, weight = CATALOG[index]
        price = np.float64(price)
        if group == "Студент" and rng.random() < 0.3:
            price *= 0.5
        used = rng.random() > UNUSED_P[category]
        day = int(rng.integers(1, 29))
        subs_rows.append(
            {
                "respondent_id": rid,
                "service": name,
                "category": category,
                "price_month_eur": round(price, 2),
                "billing_day": day,
                "used_last_30d": used,
            }
        )
        actual += price
        if not used:
            unused_count += 1
            unused_cost += price

    underestimate_factor = rng.lognormal(mean=np.log(2.3), sigma=0.35)
    estimated = actual / underestimate_factor

    forgot_trial = rng.random() < 0.70
    missed_date = rng.random() < (0.45 + 0.04 * n_subs)

    interest = 2.2 + 0.18 * n_subs
    if unused_count > 0:
        interest += 0.6
    if forgot_trial:
        interest += 0.4
    interest += rng.normal(0, 0.8)
    interest = int(np.clip(round(interest), 1, 5))

    respondents.append(
        {
            "respondent_id": rid,
            "group": group,
            "age": age,
            "n_subscriptions": n_subs,
            "estimated_month_eur": round(estimated, 2),
            "actual_month_eur": round(actual, 2),
            "unused_subscriptions": unused_count,
            "unused_cost_month_eur": round(unused_cost, 2),
            "forgot_to_cancel_trial": forgot_trial,
            "forgot_payment_date": bool(missed_date),
            "bot_interest_1to5": interest,
        }
    )

pd.DataFrame(respondents).to_csv("respondents.csv", index=False)
pd.DataFrame(subs_rows).to_csv("subscriptions.csv", index=False)
print(f"Сгенерировано: {N} респондентов, {len(subs_rows)} подписок")

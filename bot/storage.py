import sqlite3
from datetime import date


def open_db(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("""
        CREATE TABLE IF NOT EXISTS subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner INTEGER NOT NULL,
            name TEXT NOT NULL,
            cents INTEGER NOT NULL,
            currency TEXT NOT NULL,
            period TEXT NOT NULL,
            first DATE NOT NULL,
            category TEXT NOT NULL,
            trial DATE,
            lead INTEGER NOT NULL,
            unused INTEGER NOT NULL,
            notified_payment DATE,
            notified_trial DATE
        )
    """)
    db.execute(
        "CREATE INDEX IF NOT EXISTS ix_subscriptions_owner ON subscriptions(owner)"
    )
    return db


def add(db, owner, draft):
    values = draft.copy()
    values["owner"] = owner
    values["first"] = draft["first"].isoformat()
    if draft["trial"]:
        values["trial"] = draft["trial"].isoformat()

    db.execute(
        """
        INSERT INTO subscriptions
            (owner, name, cents, currency, period, first, category, trial, lead, unused)
        VALUES
            (:owner, :name, :cents, :currency, :period, :first, :category, :trial, :lead, 0)
    """,
        values,
    )
    db.commit()


def subscriptions(db, owner=None):
    if owner is None:
        rows = db.execute("SELECT * FROM subscriptions ORDER BY id")
    else:
        rows = db.execute(
            "SELECT * FROM subscriptions WHERE owner = ? ORDER BY id", (owner,)
        )

    result = []
    for row in rows:
        sub = dict(row)
        for key in ("first", "trial", "notified_payment", "notified_trial"):
            if sub[key]:
                sub[key] = date.fromisoformat(sub[key])
        result.append(sub)
    return result


def change(db, owner, ident, action):
    keys = (owner, ident)
    row = db.execute(
        "SELECT name FROM subscriptions WHERE owner = ? AND id = ?", keys
    ).fetchone()
    if not row:
        return None

    if action == "delete":
        db.execute("DELETE FROM subscriptions WHERE owner = ? AND id = ?", keys)
    elif action in ("used", "unused"):
        db.execute(
            "UPDATE subscriptions SET unused = ? WHERE owner = ? AND id = ?",
            (action == "unused", owner, ident),
        )
    db.commit()
    return row["name"]


def mark_sent(db, sub, day, payment):
    if day == payment:
        db.execute(
            "UPDATE subscriptions SET notified_payment = ? WHERE id = ?",
            (day.isoformat(), sub["id"]),
        )
    if day == sub["trial"]:
        db.execute(
            "UPDATE subscriptions SET notified_trial = ? WHERE id = ?",
            (day.isoformat(), sub["id"]),
        )
    db.commit()

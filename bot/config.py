import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
DATABASE_PATH = os.getenv("DATABASE_PATH", str(ROOT / "subkiller.db"))
TIMEZONE = ZoneInfo(os.getenv("BOT_TIMEZONE", "Europe/Moscow"))
REMINDER_HOUR = int(os.getenv("REMINDER_HOUR", "9"))

if not 0 <= REMINDER_HOUR <= 23:
    raise SystemExit("REMINDER_HOUR должен быть от 0 до 23")


def today():
    return datetime.now(TIMEZONE).date()

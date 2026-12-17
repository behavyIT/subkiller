import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    token: str
    zone: ZoneInfo
    database: str
    hour: int = 9

    def today(self):
        return datetime.now(self.zone).date()

    @classmethod
    def load(cls):
        load_dotenv(ROOT / ".env")
        token = os.getenv("BOT_TOKEN", "").strip()
        if not token:
            raise SystemExit("Укажите BOT_TOKEN от @BotFather в файле .env")
        hour = int(os.getenv("REMINDER_HOUR", "9"))
        if not 0 <= hour <= 23:
            raise SystemExit("REMINDER_HOUR должен быть от 0 до 23")
        return cls(
            token,
            ZoneInfo(os.getenv("BOT_TIMEZONE", "Europe/Moscow")),
            os.getenv("DATABASE_PATH", str(ROOT / "subkiller.db")),
            hour,
        )

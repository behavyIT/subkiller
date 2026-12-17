from zoneinfo import ZoneInfo

import pytest

from bot.config import Settings
from bot.storage import Store


@pytest.fixture
def store(tmp_path):
    db = Store(tmp_path / "test.db")
    yield db
    db.engine.dispose()


@pytest.fixture
def settings(tmp_path):
    return Settings(
        "123456:test_token",
        ZoneInfo("UTC"),
        str(tmp_path / "test.db"),
    )

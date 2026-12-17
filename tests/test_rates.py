from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest
import requests

from bot.billing import totals
from bot.rates import daily_rates
from bot.storage import Subscription


def test_daily_rates(monkeypatch):
    response = Mock(
        content=b"""
        <ValCurs Date="17.12.2026">
            <Valute>
                <CharCode>JPY</CharCode>
                <Nominal>100</Nominal>
                <Value>50,1234</Value>
            </Valute>
        </ValCurs>"""
    )
    get = Mock(return_value=response)
    monkeypatch.setattr(requests, "get", get)
    day, rates = daily_rates(date(2026, 12, 18))
    assert get.call_args.kwargs["params"] == {"date_req": "18/12/2026"}
    assert day == date(2026, 12, 17)
    assert rates == {"RUB": Decimal(1), "JPY": Decimal("0.501234")}


def test_mixed_currencies():
    subs = [
        Subscription(currency="USD", cents=2000, period="month", category="Софт"),
        Subscription(currency="EUR", cents=1000, period="month", category="Музыка"),
        Subscription(
            currency="RUB", cents=39900, period="month", category="Музыка", unused=True
        ),
    ]
    rates = {"RUB": Decimal(1), "USD": Decimal(80), "EUR": Decimal(100)}
    group = totals(subs, "RUB", rates)["RUB"]
    assert group["total"] == 299900 * 12
    assert group["unused"] == 39900 * 12
    assert group["categories"]["Музыка"] == 139900 * 12
    assert totals(subs, "EUR", rates)["EUR"]["total"] == 2999 * 12
    assert len(totals(subs)) == 3
    del rates["USD"]
    with pytest.raises(ValueError, match="USD"):
        totals(subs, "RUB", rates)


def test_unavailable_rates(monkeypatch):
    get = Mock(side_effect=[requests.Timeout(), Mock(content=b"invalid XML")])
    monkeypatch.setattr(requests, "get", get)
    for _ in range(2):
        with pytest.raises(ValueError, match="/total"):
            daily_rates(date(2026, 12, 17))

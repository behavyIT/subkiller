import ssl
from datetime import datetime
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree

import aiohttp
import certifi

URL = "https://www.cbr.ru/scripts/XML_daily.asp"
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())


async def daily_rates(today):
    try:
        params = {"date_req": today.strftime("%d/%m/%Y")}
        timeout = aiohttp.ClientTimeout(total=8)
        async with aiohttp.request(
            "GET", URL, params=params, timeout=timeout, ssl=SSL_CONTEXT
        ) as response:
            response.raise_for_status()
            root = ElementTree.fromstring(await response.read())
        day = datetime.strptime(root.attrib["Date"], "%d.%m.%Y").date()
        rates = {"RUB": Decimal(1)}

        for item in root.findall("Valute"):
            code = item.findtext("CharCode")
            value = Decimal(item.findtext("Value", "").replace(",", "."))
            nominal = Decimal(item.findtext("Nominal", ""))
            if (
                code
                and value.is_finite()
                and nominal.is_finite()
                and value > 0
                and nominal > 0
            ):
                rates[code] = value / nominal
        if len(rates) == 1:
            raise ValueError
        return day, rates
    except (
        aiohttp.ClientError,
        TimeoutError,
        ElementTree.ParseError,
        KeyError,
        ValueError,
        InvalidOperation,
    ) as error:
        raise ValueError(
            "Не удалось получить курсы ЦБ РФ. Повторите позже или используйте /total."
        ) from error

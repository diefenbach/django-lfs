"""The greeting tile of the dashboard, tested through a real request as a shop manager: it greets the manager by the
time of day, shows the weather at the shop's city (from Open-Meteo, the only part mocked, at the HTTP boundary) and
lists what is to do today. The weather is cached, and a failing weather service leaves the dashboard working."""

import datetime
import io
import json
import logging
import re
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse

import pytest
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from reviews.models import Review

from lfs.addresses.models import Address
from lfs.catalog.models import Product
from lfs.core.models import Country
from lfs.core.utils import get_default_shop
from lfs.order.models import Order
from lfs.order.settings import CLOSED, PAID, PAYMENT_FLAGGED, SENT, SUBMITTED

pytestmark = pytest.mark.django_db


def at(hour: int, minute: int = 0) -> datetime.datetime:
    """A moment on 6 December 2026 in the shop's time zone (Berlin)."""
    return timezone.make_aware(datetime.datetime(2026, 12, 6, hour, minute))


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: at(14))


@pytest.fixture(autouse=True)
def empty_cache():
    cache.clear()


GEOCODING = {"results": [{"name": "Berlin", "latitude": 52.52, "longitude": 13.41}]}
FORECAST = {"current": {"temperature_2m": 4.2, "weather_code": 3}}


@pytest.fixture
def open_meteo(mocker):
    """Open-Meteo answering with Berlin and an overcast 4.2 °C; the requests it got are in ``.calls``."""

    def answer(url: str, timeout: float) -> io.BytesIO:
        body = GEOCODING if url.startswith("https://geocoding-api.open-meteo.com/") else FORECAST
        return io.BytesIO(json.dumps(body).encode())

    return mocker.patch("lfs.manage.dashboard.weather.urlopen", side_effect=answer)


def requested(open_meteo) -> list[dict[str, list[str]]]:
    """The query parameters of the requests sent to Open-Meteo."""
    return [parse_qs(urlparse(call.args[0]).query) for call in open_meteo.call_args_list]


def greeting(manager) -> str:
    """The HTML of the greeting tile on the dashboard."""
    html = manager.get(reverse("lfs_manage_dashboard")).content.decode()
    return html.split('id="greeting"')[1].split("</section>")[0]


def set_city(city: str, country: str = "DE") -> None:
    """Sets the city and the default country of the shop the dashboard shows (other tests' fixtures may add more
    shops)."""
    shop = get_default_shop()
    shop.city = city
    shop.default_country = Country.objects.get_or_create(code=country, defaults={"name": country})[0]
    shop.save()


@pytest.mark.parametrize(
    "hour, minute, salutation",
    [
        (4, 59, "Good evening"),
        (5, 0, "Good morning"),
        (10, 59, "Good morning"),
        (11, 0, "Good afternoon"),
        (17, 59, "Good afternoon"),
        (18, 0, "Good evening"),
    ],
)
def test_greets_by_the_time_of_day_in_the_shops_time_zone(manager, monkeypatch, hour, minute, salutation):
    monkeypatch.setattr(timezone, "now", lambda: at(hour, minute))

    assert f"{salutation}, admin" in greeting(manager)


def test_greets_the_manager_by_their_first_name(manager, admin_user):
    admin_user.first_name = "Kim"
    admin_user.save()

    assert "Good afternoon, Kim" in greeting(manager)


def test_lists_what_is_to_do_today(manager):
    address = Address.objects.create()
    for number, state in enumerate([SUBMITTED, PAID, PAID]):
        Order.objects.create(invoice_address=address, shipping_address=address, state=state, number=str(number))
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    Review.objects.create(content=lamp, user_name="A", score=5, active=False)

    html = greeting(manager)

    assert "3 orders to process" in html
    assert "1 review to moderate" in html
    assert "rating mail" not in html  # none due
    assert "out of stock" not in html  # no product manages its stock
    assert "Nothing to do" not in html


def follow(manager, html: str, task: str):
    """Follows the task of the greeting that mentions ``task``: submits its form or opens its link, and returns the
    page it leads to."""
    [item] = [item for item in re.findall(r"<li[^>]*>(.*?)</li>", html, re.S) if task in item]
    if "<form" not in item:
        return manager.get(re.search(r'href="([^"]+)"', item).group(1))
    action = re.search(r'action="([^"]+)"', item).group(1)
    fields = dict(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', item))
    return manager.post(action, fields, follow=True)


def test_each_task_leads_to_the_filtered_list_of_what_is_to_do(manager):
    address = Address.objects.create()

    def order(state: int, number: str, days_closed: int = 0) -> Order:
        o = Order.objects.create(invoice_address=address, shipping_address=address, state=state, number=number)
        Order.objects.filter(pk=o.pk).update(state_modified=at(14) - datetime.timedelta(days=days_closed))
        return o

    waiting, flagged = order(SUBMITTED, "1"), order(PAYMENT_FLAGGED, "2")
    order(SENT, "3")
    due = order(CLOSED, "4", days_closed=20)
    lamp = Product.objects.create(name="Lamp", slug="lamp", active=True, manage_stock_amount=True, stock_amount=0)
    Product.objects.create(name="Vase", slug="vase", active=False, manage_stock_amount=True, stock_amount=0)
    Product.objects.create(name="Chair", slug="chair", manage_stock_amount=True, stock_amount=5)
    Product.objects.create(name="Table", slug="table", manage_stock_amount=False, stock_amount=0)
    Review.objects.create(content=lamp, user_name="A", score=5, active=False)
    Review.objects.create(content=lamp, user_name="B", score=4, active=True)
    html = greeting(manager)

    orders = follow(manager, html, "orders to process").context["orders_with_data"]
    reviews = follow(manager, html, "review to moderate").context["reviews_with_data"]
    mails = list(follow(manager, html, "rating mail is due").context["page"].object_list)
    products = follow(manager, html, "product is out of stock").context["products_with_data"]

    assert {row["order"] for row in orders} == {waiting, flagged}
    assert [row["review"].user_name for row in reviews] == ["A"]
    assert mails == [due]
    assert [row["product"] for row in products] == [lamp]


def test_says_when_there_is_nothing_to_do(manager):
    assert "Nothing to do today." in greeting(manager)


def test_shows_the_weather_at_the_shops_city(manager, open_meteo):
    set_city("Berlin")

    html = greeting(manager)

    assert "Berlin" in html
    assert "4 °C" in html
    assert "Overcast" in html
    place, forecast = requested(open_meteo)
    assert (place["name"], place["countryCode"]) == (["Berlin"], ["DE"])  # the code of the default country
    assert (forecast["latitude"], forecast["longitude"]) == (["52.52"], ["13.41"])


def test_asks_for_the_weather_only_once_in_half_an_hour(manager, open_meteo):
    set_city("Berlin")

    greeting(manager)
    html = greeting(manager)

    assert "4 °C" in html
    assert open_meteo.call_count == 2  # the city and the weather, once


def test_shows_no_weather_without_a_city(manager, open_meteo):
    html = greeting(manager)

    assert "°C" not in html
    assert open_meteo.call_count == 0


def test_a_failing_weather_service_is_logged_and_leaves_the_dashboard_working(manager, mocker, caplog):
    set_city("Berlin")
    service = mocker.patch("lfs.manage.dashboard.weather.urlopen", side_effect=URLError("timed out"))

    with caplog.at_level(logging.WARNING, logger="lfs.manage.dashboard.weather"):
        html = greeting(manager)
        greeting(manager)  # not asked again right away

    assert "°C" not in html
    assert "Good afternoon" in html
    assert service.call_count == 1
    assert any(record.exc_info and "Berlin" in record.getMessage() for record in caplog.records)


def test_an_unknown_city_shows_no_weather(manager, mocker):
    set_city("Nowhere")
    mocker.patch("lfs.manage.dashboard.weather.urlopen", return_value=io.BytesIO(b'{"generationtime_ms": 0.5}'))

    assert "°C" not in greeting(manager)

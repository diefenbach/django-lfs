"""The management shows values in one format each (the formats of lfs.manage.templatetags.lfs_manage_tags), in
German and in English: date and time in the language's short format without weekday, a date alone where there is no
time, money with the shop's currency, a percentage as "19 %", whole quantities without decimals, an empty value as
"–" and the active state as a badge "Active"/"Inactive". Tested through a representative page for each format."""

import datetime
import re
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse
from reviews.models import Review

from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Product
from lfs.customer.models import Customer
from lfs.order.models import Order
from lfs.tax.models import Tax
from lfs.voucher.models import Voucher

pytestmark = pytest.mark.django_db

BERLIN = ZoneInfo("Europe/Berlin")
MONDAY_MORNING = datetime.datetime(2026, 12, 14, 8, 50, tzinfo=BERLIN)


def text(html: str) -> str:
    """The text of a page, tags removed and whitespace collapsed."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


@pytest.fixture
def placed_order(order) -> Order:
    Order.objects.filter(pk=order.pk).update(created=MONDAY_MORNING, state_modified=MONDAY_MORNING)
    return Order.objects.get(pk=order.pk)


class TestDateTime:
    @pytest.mark.parametrize(
        "language,shown", [("de", "14.12.2026 08:50"), ("en", "12/14/2026 8:50 a.m.")], ids=["de", "en"]
    )
    def test_the_order_page_shows_created_and_status_changed_in_the_short_format(
        self, manager, settings, placed_order, language, shown
    ):
        settings.LANGUAGE_CODE = language

        page = text(manager.get(reverse("lfs_manage_order", args=[placed_order.pk])).content.decode())

        assert page.count(shown) >= 2  # created and status changed, as in the order list
        assert "December" not in page and "Dezember" not in page

    def test_the_dashboards_latest_orders_show_no_weekday(self, manager, settings, placed_order):
        settings.LANGUAGE_CODE = "de"

        html = manager.get(reverse("lfs_manage_dashboard")).content.decode()

        row = re.search(r"<tr[^>]*>(?:(?!</tr>).)*ORD-001.*?</tr>", html, re.S).group(0)
        cells = [c.strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        assert cells[1] == "14.12.2026 08:50"

    @pytest.mark.parametrize("language,shown", [("de", "14.12.2026"), ("en", "12/14/2026")], ids=["de", "en"])
    def test_the_voucher_list_shows_its_dates_in_the_languages_short_date_format(
        self, manager, settings, voucher, language, shown
    ):
        settings.LANGUAGE_CODE = language
        Voucher.objects.filter(pk=voucher.pk).update(start_date=datetime.date(2026, 12, 14))

        url = reverse("lfs_manage_voucher_group_vouchers", args=[voucher.group_id])
        page = text(manager.get(url).content.decode())

        assert shown in page


class TestMoney:
    def test_an_absolute_voucher_shows_the_shops_currency(self, manager, settings, voucher):
        settings.LFS_CURRENCY = "CHF"

        url = reverse("lfs_manage_voucher_group_vouchers", args=[voucher.group_id])
        page = text(manager.get(url).content.decode())

        assert "25.00 CHF" in page
        assert "€" not in page

    def test_the_customer_list_shows_the_cart_total_as_plain_text_not_as_a_badge(self, manager, customer):
        lamp = Product.objects.create(name="Lamp", slug="lamp", price=12, active=True)
        cart = Cart.objects.create(session=customer.session)
        CartItem.objects.create(cart=cart, product=lamp, amount=1)

        html = manager.get(reverse("lfs_manage_customers")).content.decode()

        cell = re.search(r"<td[^>]*>\s*([^<]*12[.,]00 EUR[^<]*)</td>", html)
        assert cell, "the cart total is a plain cell"


class TestPercent:
    @pytest.mark.parametrize(
        "language,rate,shown",
        [("de", 19, "19\xa0%"), ("en", 19, "19\xa0%"), ("de", 5.5, "5,5\xa0%"), ("en", 5.5, "5.5\xa0%")],
        ids=["de", "en", "de-decimal", "en-decimal"],
    )
    def test_the_product_tax_list_shows_the_rate_as_percent(self, manager, settings, language, rate, shown):
        settings.LANGUAGE_CODE = language
        tax = Tax.objects.create(rate=rate)

        page = manager.get(reverse("lfs_manage_tax", args=[tax.pk])).content.decode()

        assert shown in page

    def test_the_customer_tax_list_shows_the_rate_as_percent(self, manager, settings):
        from lfs.customer_tax.models import CustomerTax

        settings.LANGUAGE_CODE = "de"
        tax = CustomerTax.objects.create(rate=7)

        page = manager.get(reverse("lfs_manage_customer_tax", args=[tax.pk])).content.decode()

        assert "7\xa0%" in page
        assert "7,0" not in page

    def test_the_tax_select_of_the_voucher_form_offers_rates_as_percent(self, manager, settings, voucher_group):
        settings.LANGUAGE_CODE = "de"
        Tax.objects.create(rate=19)

        html = manager.get(reverse("lfs_manage_voucher_group_vouchers", args=[voucher_group.pk])).content.decode()

        select = re.search(r'<select name="tax".*?</select>', html, re.S).group(0)
        options = re.findall(r"<option[^>]*>([^<]*)</option>", select)
        assert options == ["–", "19\xa0%"]

    def test_a_tax_reads_as_its_rate_in_percent_in_every_select(self, settings):
        settings.LANGUAGE_CODE = "de"

        assert str(Tax(rate=7)) == "7\xa0%"
        assert str(Tax(rate=10.7)) == "10,7\xa0%"


class TestQuantity:
    @pytest.mark.parametrize("language", ["de", "en"])
    def test_the_cart_page_shows_whole_quantities_without_decimals(self, manager, settings, language):
        settings.LANGUAGE_CODE = language
        lamp = Product.objects.create(name="Lamp", slug="lamp", price=12, active=True)
        cart = Cart.objects.create(session="s1")
        CartItem.objects.create(cart=cart, product=lamp, amount=296)

        page = text(manager.get(reverse("lfs_manage_cart", args=[cart.pk])).content.decode())

        assert "296" in page
        assert "296,0" not in page and "296.0" not in page

    def test_the_cart_list_shows_the_product_names_not_a_python_list(self, manager):
        lamp = Product.objects.create(name="Lamp", slug="lamp", price=12, active=True)
        chair = Product.objects.create(name="Chair", slug="chair", price=12, active=True)
        cart = Cart.objects.create(session="s1")
        CartItem.objects.create(cart=cart, product=lamp, amount=1)
        CartItem.objects.create(cart=cart, product=chair, amount=1)

        page = text(manager.get(reverse("lfs_manage_carts")).content.decode())

        assert "Lamp, Chair" in page
        assert "[" not in page.split("Lamp")[0][-5:]


class TestEmptyValue:
    def test_the_customer_list_shows_a_dash_for_a_customer_without_name(self, manager):
        Customer.objects.create(session="anonymous")

        html = manager.get(reverse("lfs_manage_customers")).content.decode()

        cells = [c.strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", html, re.S)]
        assert cells[1:4] == ["–", "–", "0"]

    def test_the_cart_page_names_an_anonymous_customer_not_none(self, manager, settings):
        settings.LANGUAGE_CODE = "de"
        cart = Cart.objects.create(session="s1")
        Customer.objects.create(session="s1")

        page = text(manager.get(reverse("lfs_manage_cart", args=[cart.pk])).content.decode())

        assert "None" not in page
        assert "Anonym" in page

    def test_the_product_list_shows_a_dash_for_a_missing_sku_and_the_sku_as_plain_text(self, manager):
        Product.objects.create(name="Lamp", slug="lamp", sku="L-1")
        Product.objects.create(name="Chair", slug="chair")

        html = manager.get(reverse("lfs_manage_products_list")).content.decode()

        assert "<code>" not in html
        assert "—" not in html
        assert re.search(r"<td>\s*L-1\s*</td>", html)
        assert re.search(r"<td>\s*–\s*</td>", html)


class TestActiveBadge:
    @pytest.mark.parametrize(
        "language,active,inactive", [("de", "Aktiv", "Inaktiv"), ("en", "Active", "Inactive")], ids=["de", "en"]
    )
    def test_the_review_list_shows_the_state_as_a_badge_with_words(self, manager, settings, language, active, inactive):
        settings.LANGUAGE_CODE = language
        lamp = Product.objects.create(name="Lamp", slug="lamp")
        Review.objects.create(content=lamp, user_name="Anna", score=4, active=True)
        Review.objects.create(content=lamp, user_name="Bob", score=4, active=False)

        html = manager.get(reverse("lfs_manage_reviews")).content.decode()

        badges = re.findall(r'<span class="badge[^"]*">([^<]*)</span>', html)
        assert active in badges and inactive in badges

    def test_the_product_picker_shows_the_state_as_a_badge_with_words(self, manager, settings):
        settings.LANGUAGE_CODE = "de"
        from lfs.marketing.models import Topseller

        Topseller.objects.create(product=Product.objects.create(name="Lamp", slug="lamp", active=False))

        html = manager.get(reverse("lfs_manage_topseller")).content.decode()

        assert re.search(r'<span class="badge[^"]*">Inaktiv</span>', html)


@pytest.mark.parametrize("rate", [Decimal("19"), 19.0, 19])
def test_a_rate_is_shown_without_trailing_zeros(rate, settings):
    from lfs.core.utils import format_percent

    settings.LANGUAGE_CODE = "de"

    assert format_percent(rate) == "19\xa0%"

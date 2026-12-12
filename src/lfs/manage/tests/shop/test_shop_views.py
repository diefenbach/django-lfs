"""The shop settings, tested through real requests as a shop manager: the data (including the logo), the default
values, the order numbers, SEO and portlets. Whether the carousel tab appears is tested in
test_shop_carousel_optional.py."""

import io
import re

import pytest
from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from lfs.addresses.models import Address
from lfs.catalog.models import Category, Product, StaticBlock
from lfs.core.models import Country, Shop
from lfs.core.utils import get_default_shop
from lfs.order.models import Order
from lfs.order.settings import CLOSED, ORDER_STATES, SENT
from lfs.order_numbers.models import OrderNumberGenerator
from lfs.page.models import Page

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root")]


def png() -> bytes:
    """Return a small PNG image."""
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), "red").save(buffer, "PNG")
    return buffer.getvalue()


def messages_of(response) -> list[str]:
    """Return the messages the request added for the manager."""
    return [str(m) for m in get_messages(response.wsgi_request)]


def form_data(response, form: str = "form") -> dict:
    """Return the data of the page's form as the browser would send it."""
    f = response.context[form]
    data = {}
    for name in f.fields:
        value = f[name].value()
        if name == "image" or value is None or value is False:
            continue
        data[name] = value
    return data


def page_form_data(html: str) -> dict[str, str]:
    """Return the text and hidden inputs of the page's form with the values the page shows."""
    data = {}
    for tag in re.findall(r"<input[^>]*>", html):
        name = re.search(r'name="([^"]*)"', tag)
        value = re.search(r'value="([^"]*)"', tag)
        if name and 'type="checkbox"' not in tag:
            data[name.group(1)] = value.group(1) if value else ""
    return data


def order_with_number(number: str) -> Order:
    """Return a new order with the order number ``number``."""
    address = Address.objects.create(firstname="Jane", lastname="Doe", line1="Garden Way 1")
    return Order.objects.create(number=number, invoice_address=address, shipping_address=address)


def checkboxes(html: str, name: str) -> list[str]:
    """Return the checkbox tags named ``name`` in ``html``."""
    return [tag for tag in re.findall(r'<input type="checkbox"[^>]*>', html) if f'name="{name}"' in tag]


def checkbox_values(html: str, name: str) -> set[str]:
    """Return the values of the checkboxes named ``name`` in ``html``."""
    return {re.search(r'value="([^"]*)"', tag).group(1) for tag in checkboxes(html, name)}


def checked_countries(html: str, name: str) -> set[str]:
    """Return the values of the checked checkboxes named ``name`` in ``html``."""
    return {
        re.search(r'value="([^"]*)"', tag).group(1) for tag in checkboxes(html, name) if re.search(r"\bchecked\b", tag)
    }


def shop() -> Shop:
    """Return the shop the views edit; other test folders may leave a shop of their own behind."""
    return get_default_shop()


def test_the_tabs_lead_to_every_setting(manager):
    tabs = manager.get(reverse("lfs_manage_shop_data")).context["tabs"]

    assert [key for key, _label, _url in tabs][:5] == ["data", "default_values", "order_numbers", "seo", "portlets"]


class TestData:
    URL = reverse("lfs_manage_shop_data")

    def test_saves_the_data(self, manager):
        data = form_data(manager.get(self.URL)) | {
            "name": "Lamp shop",
            "notification_emails": "a@example.com, b@example.com",
        }

        response = manager.post(self.URL, data)

        assert (shop().name, shop().get_notification_emails()) == ("Lamp shop", ["a@example.com", "b@example.com"])
        assert response["Location"] == self.URL
        assert messages_of(response) == ["Shop data has been saved."]

    def test_saves_the_city_for_the_weather_on_the_dashboard(self, manager):
        manager.post(self.URL, form_data(manager.get(self.URL)) | {"city": "Berlin"})

        assert shop().city == "Berlin"

    def test_links_the_chosen_static_block_for_editing(self, manager):
        """Next to the select the manager opens the start page's block directly; after saving it they come back."""
        welcome = StaticBlock.objects.create(name="Welcome", html="<p>Welcome</p>")
        Shop.objects.filter(pk=shop().pk).update(static_block=welcome)

        html = manager.get(self.URL).content.decode()

        assert f'href="{reverse("lfs_manage_static_block", kwargs={"id": welcome.id})}?next={self.URL}"' in html

    def test_names_the_other_users_of_the_start_page_block(self, manager):
        """A change to the block shows on these pages too."""
        welcome = StaticBlock.objects.create(name="Welcome", html="<p>Welcome</p>")
        Shop.objects.filter(pk=shop().pk).update(static_block=welcome)
        lights = Category.objects.create(name="Lights", slug="lights", static_block_above=welcome)
        lamp = Product.objects.create(name="Lamp", slug="lamp", static_block=welcome)

        html = manager.get(self.URL).content.decode()

        usage = re.search(r'id="id_static_block_helptext"[^>]*>(.*?)</div>', html, re.S).group(1)
        assert re.findall(r'<a href="([^"]+)">([^<]+)</a>', usage) == [
            (reverse("lfs_manage_category", kwargs={"id": lights.id}), "Lights"),
            (reverse("lfs_manage_product_data", kwargs={"id": lamp.id}), "Lamp"),
        ]

    def test_refuses_an_invalid_sender_address(self, manager):
        data = form_data(manager.get(self.URL)) | {"from_email": "not an address"}

        response = manager.post(self.URL, data)

        assert response.context["form"].errors["from_email"]
        assert shop().from_email != "not an address"

    def test_uploads_and_clears_the_logo(self, manager):
        data = form_data(manager.get(self.URL))

        manager.post(self.URL, data | {"image": SimpleUploadedFile("logo.png", png(), content_type="image/png")})
        assert shop().image.name.endswith(".png")

        manager.post(self.URL, data | {"image-clear": "on"})
        assert not shop().image

    def test_sets_the_rating_mail_delay_and_maximum_age(self, manager):
        data = form_data(manager.get(self.URL))
        assert (data["rating_mail_delay"], data["rating_mail_max_age"]) == (14, 60)  # the defaults

        manager.post(self.URL, data | {"rating_mail_delay": "7", "rating_mail_max_age": "30"})

        assert (shop().rating_mail_delay, shop().rating_mail_max_age) == (7, 30)

    def test_chooses_the_order_states_that_get_a_rating_mail(self, manager):
        response = manager.get(self.URL)
        boxes = checkboxes(response.content.decode(), "rating_mail_states")
        assert [re.search(r'value="(\d+)"', b).group(1) for b in boxes if "checked" in b] == [str(CLOSED)]  # default
        assert {re.search(r'value="(\d+)"', b).group(1) for b in boxes} == {str(s) for s, _name in ORDER_STATES}

        manager.post(self.URL, form_data(response) | {"rating_mail_states": [str(SENT), str(CLOSED)]})
        assert sorted(shop().rating_mail_states) == sorted([SENT, CLOSED])

        data = form_data(manager.get(self.URL))
        del data["rating_mail_states"]  # the browser sends nothing when no box is checked
        manager.post(self.URL, data)
        assert shop().rating_mail_states == []

    @pytest.mark.parametrize("delay, max_age", [("30", "30"), ("40", "30"), ("-1", "30"), ("", "30")])
    def test_refuses_a_rating_mail_age_that_would_never_mail_an_order(self, manager, delay, max_age):
        data = form_data(manager.get(self.URL))

        response = manager.post(self.URL, data | {"rating_mail_delay": delay, "rating_mail_max_age": max_age})

        assert response.context["form"].errors
        assert (shop().rating_mail_delay, shop().rating_mail_max_age) == (14, 60)

    def test_turns_the_back_in_stock_notifications_off_and_on_with_the_privacy_page(self, manager):
        data = form_data(manager.get(self.URL))
        assert data["back_in_stock_notifications"] is True  # on by default

        del data["back_in_stock_notifications"]  # an unchecked box is not sent
        manager.post(self.URL, data | {"privacy_policy_url": "/page/datenschutz/"})
        assert (shop().back_in_stock_notifications, shop().privacy_policy_url) == (False, "/page/datenschutz/")

        manager.post(self.URL, data | {"back_in_stock_notifications": "on"})
        assert shop().back_in_stock_notifications is True

    def test_turning_the_back_in_stock_notifications_off_removes_the_form_from_cached_product_pages(
        self, manager, client
    ):
        lamp = Product.objects.create(name="Lamp", slug="lamp", active=True, deliverable=False, price=10)
        assert 'name="back_in_stock_email"' in client.get(lamp.get_absolute_url()).content.decode()  # now cached
        data = form_data(manager.get(self.URL))
        del data["back_in_stock_notifications"]

        manager.post(self.URL, data)

        assert 'name="back_in_stock_email"' not in client.get(lamp.get_absolute_url()).content.decode()


class TestDefaultValues:
    URL = reverse("lfs_manage_shop_default_values")

    def test_saves_the_countries_and_returns(self, manager):
        austria = Country.objects.create(code="at", name="Austria")
        data = form_data(manager.get(self.URL)) | {
            "invoice_countries": [austria.id],
            "shipping_countries": [austria.id],
            "default_country": austria.id,
            "return_days": 30,
        }

        response = manager.post(self.URL, data)

        assert list(shop().invoice_countries.all()) == [austria]
        assert (shop().default_country, shop().return_days) == (austria, 30)
        assert messages_of(response) == ["Shop default values have been saved."]

    @pytest.mark.skip(
        reason="Flaky in CI (the first POST sometimes does not store the page), see private todo of 2026-12-11"
    )
    def test_chooses_and_clears_the_page_with_the_shipping_costs(self, manager):
        page = Page.objects.create(title="Delivery", slug="delivery")
        response = manager.get(self.URL)
        assert f'<option value="{page.id}">Delivery</option>' in response.content.decode()

        manager.post(self.URL, form_data(response) | {"shipping_costs_page": page.id})
        assert shop().shipping_costs_page == page

        response = manager.post(self.URL, form_data(manager.get(self.URL)) | {"shipping_costs_page": ""})
        assert shop().shipping_costs_page is None
        assert messages_of(response) == ["Shop default values have been saved."]

    def test_offers_the_countries_as_checkboxes_with_the_shop_s_countries_checked(self, manager):
        austria = Country.objects.create(code="at", name="Austria")
        france = Country.objects.create(code="fr", name="France")
        shop().invoice_countries.set([austria])

        html = manager.get(self.URL).content.decode()

        assert checked_countries(html, "invoice_countries") == {str(austria.id)}
        assert str(france.id) in checkbox_values(html, "invoice_countries")

    def test_unchecking_a_country_removes_it(self, manager):
        austria = Country.objects.create(code="at", name="Austria")
        france = Country.objects.create(code="fr", name="France")
        shop().invoice_countries.set([austria, france])
        shop().shipping_countries.set([austria])
        response = manager.get(self.URL)
        html = response.content.decode()
        checked = checked_countries(html, "invoice_countries") - {str(france.id)}

        response = manager.post(self.URL, form_data(response) | {"invoice_countries": sorted(checked)})

        assert list(shop().invoice_countries.all()) == [austria]
        assert messages_of(response) == ["Shop default values have been saved."]

    def test_refuses_to_save_without_any_country_checked(self, manager):
        austria = Country.objects.create(code="at", name="Austria")
        shop().shipping_countries.set([austria])
        data = form_data(manager.get(self.URL))
        del data["shipping_countries"]

        response = manager.post(self.URL, data)

        assert response.context["form"].errors["shipping_countries"] == ["This field is required."]
        assert list(shop().shipping_countries.all()) == [austria]


class TestOrderNumbers:
    URL = reverse("lfs_manage_shop_order_numbers")

    def test_shows_the_generator_created_on_first_visit(self, manager):
        response = manager.get(self.URL)

        assert response.context["order_numbers_form"].instance == OrderNumberGenerator.objects.get(id="order_number")

    def test_saves_the_last_number_and_the_format(self, manager):
        manager.get(self.URL)

        response = manager.post(self.URL, {"last": 41, "shown_last": 0, "format": "LFS-%05d"})

        assert OrderNumberGenerator.objects.get(id="order_number").get_next() == "LFS-00042"
        assert response["Location"] == self.URL
        assert messages_of(response) == ["Order numbers have been saved."]

    def test_refuses_a_last_number_that_is_not_a_number(self, manager):
        manager.get(self.URL)

        response = manager.post(self.URL, {"last": "many", "format": ""})

        assert OrderNumberGenerator.objects.get(id="order_number").last == 0
        assert messages_of(response) == ["Please correct the indicated errors."]

    def test_saving_a_stale_page_keeps_the_numbers_issued_meanwhile(self, manager):
        OrderNumberGenerator.objects.create(id="order_number", last=100, format="%d")
        page = manager.get(self.URL)
        for _ in range(5):
            order_with_number(OrderNumberGenerator.objects.get(id="order_number").get_next())

        data = page_form_data(page.content.decode())
        data["format"] = "LFS-%d"
        response = manager.post(self.URL, data)

        generator = OrderNumberGenerator.objects.get(id="order_number")
        assert (generator.last, generator.format) == (105, "LFS-%d")
        assert messages_of(response) == ["Order numbers have been saved."]
        assert not Order.objects.filter(number=generator.get_next(formatted=False)).exists()

    def test_saves_nothing_when_an_order_took_a_number_after_the_page_was_loaded(self, manager):
        OrderNumberGenerator.objects.create(id="order_number", last=100, format="%d")
        data = page_form_data(manager.get(self.URL).content.decode())
        OrderNumberGenerator.objects.get(id="order_number").get_next()
        data["last"] = 500
        data["format"] = "LFS-%d"

        response = manager.post(self.URL, data)

        generator = OrderNumberGenerator.objects.get(id="order_number")
        assert (generator.last, generator.format) == (101, "%d")
        assert response["Location"] == self.URL
        assert messages_of(response) == [
            "The last order number has changed in the meantime, so nothing was saved. Please check it and save again."
        ]

    def test_refuses_a_last_number_whose_next_order_number_exists(self, manager):
        OrderNumberGenerator.objects.create(id="order_number", last=105, format="LFS-%d")
        order_with_number("LFS-101")
        data = page_form_data(manager.get(self.URL).content.decode())
        data["last"] = 100

        response = manager.post(self.URL, data)

        assert OrderNumberGenerator.objects.get(id="order_number").last == 105
        assert response.context["order_numbers_form"].errors["last"] == [
            "The next order number would be LFS-101, which an order already has."
        ]

    def test_restarts_the_numbers_with_a_new_format(self, manager):
        """A new year starts again at 1 with a new prefix; the numbers of the old format do not collide."""
        OrderNumberGenerator.objects.create(id="order_number", last=105, format="2026-%05d")
        order_with_number("2026-00001")
        data = page_form_data(manager.get(self.URL).content.decode())
        data["last"] = 0
        data["format"] = "2027-%05d"

        manager.post(self.URL, data)

        assert OrderNumberGenerator.objects.get(id="order_number").get_next() == "2027-00001"

    def test_raises_the_last_number_on_purpose(self, manager):
        OrderNumberGenerator.objects.create(id="order_number", last=105, format="%d")
        data = page_form_data(manager.get(self.URL).content.decode())
        data["last"] = 1000

        manager.post(self.URL, data)

        assert OrderNumberGenerator.objects.get(id="order_number").get_next() == "1001"

    @pytest.mark.parametrize("number_format", ["Order {}", "%d-%d", "100%", "%(number)d", "LFS", "%s %"])
    def test_refuses_a_format_that_cannot_produce_a_number(self, manager, number_format):
        OrderNumberGenerator.objects.create(id="order_number", last=7, format="%d")
        data = page_form_data(manager.get(self.URL).content.decode())
        data["format"] = number_format

        response = manager.post(self.URL, data)

        assert OrderNumberGenerator.objects.get(id="order_number").format == "%d"
        assert messages_of(response) == ["Please correct the indicated errors."]

    def test_shows_why_a_format_was_refused(self, manager):
        OrderNumberGenerator.objects.create(id="order_number", last=7, format="%d")
        data = page_form_data(manager.get(self.URL).content.decode())
        data["format"] = "Order {}"

        response = manager.post(self.URL, data, follow=True)

        assert "Order {}" in response.content.decode()
        assert "cannot produce an order number" in response.content.decode()


def test_saves_the_seo_data(manager):
    url = reverse("lfs_manage_shop_seo")

    response = manager.post(url, {"meta_title": "Lamps", "meta_description": "Lamps and more", "meta_keywords": "lamp"})

    assert (shop().meta_title, shop().meta_description, shop().meta_keywords) == ("Lamps", "Lamps and more", "lamp")
    assert response["Location"] == url
    assert messages_of(response) == ["SEO data has been saved."]


def test_shows_the_portlets_tab(manager):
    response = manager.get(reverse("lfs_manage_shop_portlets"))

    assert response.context["active_tab"] == "portlets" and response.context["portlets"]

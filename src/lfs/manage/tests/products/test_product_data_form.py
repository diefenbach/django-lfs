"""The data tab of a product and of a variant shows required marks, errors and help texts in the same markup as the
crispy forms of the other management pages; the manufacturer form serves as the reference."""

import re

import pytest
from django.test import Client
from django.urls import reverse

from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.manufacturer.models import Manufacturer

pytestmark = pytest.mark.django_db


def squash(html: str) -> str:
    """Collapse runs of whitespace, so markup compares independent of the template's indentation."""
    return re.sub(r"\s+", " ", html).strip()


def label(html: str, field: str) -> str:
    """Return the ``<label>`` of ``field``."""
    return squash(re.search(rf'<label\s+for="id_{field}".*?</label>', html, re.S).group(0))


def error(html: str, field: str) -> str:
    """Return the error block below ``field``."""
    return squash(re.search(rf'<div id="id_{field}_error".*?</div>', html, re.S).group(0))


def input_classes(html: str, field: str) -> set[str]:
    """Return the CSS classes of the input of ``field``."""
    tag = re.search(rf'<input[^>]*id="id_{field}"[^>]*>', html).group(0)
    return set(re.search(r'class="([^"]*)"', tag).group(1).split())


def manufacturer_page_with_duplicate_slug(client: Client) -> str:
    """Save a manufacturer under the slug of another one; return the page with the error."""
    Manufacturer.objects.create(name="Taken", slug="taken")
    acme = Manufacturer.objects.create(name="Acme", slug="acme")
    response = client.post(
        reverse("lfs_manage_manufacturer", kwargs={"id": acme.id}), {"name": "Acme", "slug": "taken"}
    )
    return response.content.decode()


def product_page_with_duplicate_slug(client: Client, product: Product) -> str:
    """Save ``product`` under the slug of another product; return the page with the error."""
    Product.objects.create(name="Taken", slug="taken")
    response = client.post(
        reverse("lfs_manage_product_data", kwargs={"id": product.id}),
        {
            "name": product.name,
            "slug": "taken",
            "price": "1",
            "for_sale_price": "0",
            "active_for_sale": "0",
            "template": "0",
        },
    )
    assert response.status_code == 200
    return response.content.decode()


@pytest.fixture
def lamp(shop) -> Product:
    return Product.objects.create(name="Lamp", slug="lamp", price=10)


@pytest.fixture
def red_lamp(shop) -> Product:
    parent = Product.objects.create(name="Lamp", slug="lamp", sub_type=PRODUCT_WITH_VARIANTS)
    return Product.objects.create(name="Red lamp", slug="red-lamp", sub_type=VARIANT, parent=parent)


@pytest.mark.parametrize("fixture", ["lamp", "red_lamp"])
def test_a_duplicate_slug_shows_at_the_field_like_in_the_manufacturer_form(manager, fixture, request, settings):
    settings.LANGUAGE_CODE = "de"
    product = request.getfixturevalue(fixture)

    product_html = product_page_with_duplicate_slug(manager, product)
    manufacturer_html = manufacturer_page_with_duplicate_slug(manager)

    assert error(product_html, "slug") == error(manufacturer_html, "slug").replace("Hersteller", "Produkt")
    assert input_classes(product_html, "slug") >= {"form-control", "is-invalid"}


def test_a_duplicate_manufacturer_slug_names_the_manufacturer_in_german(manager, settings):
    settings.LANGUAGE_CODE = "de"

    html = manufacturer_page_with_duplicate_slug(manager)

    assert "Hersteller mit diesem Wert für das Feld Slug existiert bereits." in html


def test_a_duplicate_product_slug_names_the_product_in_german(manager, lamp, settings):
    settings.LANGUAGE_CODE = "de"

    html = product_page_with_duplicate_slug(manager, lamp)

    assert "Produkt mit diesem Wert für das Feld Slug existiert bereits." in html


@pytest.mark.parametrize("fixture", ["lamp", "red_lamp"])
def test_the_required_slug_is_marked_like_in_the_manufacturer_form(manager, fixture, request):
    product = request.getfixturevalue(fixture)
    acme = Manufacturer.objects.create(name="Acme", slug="acme")

    product_html = manager.get(reverse("lfs_manage_product_data", kwargs={"id": product.id})).content.decode()
    manufacturer_html = manager.get(reverse("lfs_manage_manufacturer", kwargs={"id": acme.id})).content.decode()

    assert label(product_html, "slug") == label(manufacturer_html, "slug")


def test_optional_fields_have_no_required_mark(manager, lamp):
    html = manager.get(reverse("lfs_manage_product_data", kwargs={"id": lamp.id})).content.decode()

    assert "asteriskField" not in label(html, "name")


@pytest.mark.parametrize("field", ["name", "slug", "sku"])
def test_shows_the_help_texts_of_the_model(manager, lamp, field):
    html = manager.get(reverse("lfs_manage_product_data", kwargs={"id": lamp.id})).content.decode()

    help_text = re.search(rf'<div id="id_{field}_helptext" class="form-text">(.*?)</div>', html, re.S)
    assert help_text and help_text.group(1).strip() == str(Product._meta.get_field(field).help_text)


def test_only_the_products_name_field_is_labelled_name(manager: Client):
    """The filter of the product list beside the form had the label "Name" too, so a screen reader (and a test that
    looks a field up by its label) found two fields called "Name" on every product page."""
    product = Product.objects.create(name="Shirt", slug="shirt")

    html = manager.get(reverse("lfs_manage_product_data", kwargs={"id": product.id})).content.decode()

    labels = [squash(re.sub(r"<[^>]+>", " ", text)) for text in re.findall(r"<label\b.*?</label>", html, re.S)]
    assert labels.count("Name") == 1
    assert "Filter by name" in labels

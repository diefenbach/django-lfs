"""The SEO tabs of products, categories and manufacturers follow the same rules: the meta title is optional (the shop
page then shows the name), holds up to 100 characters, and the fields come in the same order."""

import re
from typing import Callable

import pytest
from django.db import models
from django.test import Client
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, VARIANT
from lfs.manufacturer.models import Manufacturer

pytestmark = pytest.mark.django_db


def lamp() -> Product:
    return Product.objects.create(name="Lamp", slug="lamp", active=True, price=10)


def lights() -> Category:
    return Category.objects.create(name="Lights", slug="lights")


def acme() -> Manufacturer:
    return Manufacturer.objects.create(name="Acme", slug="acme")


OBJECTS: dict[str, tuple[Callable[[], models.Model], str]] = {
    "product": (lamp, "lfs_manage_product_seo"),
    "category": (lights, "lfs_manage_category_seo"),
    "manufacturer": (acme, "lfs_manage_manufacturer_seo"),
}


@pytest.fixture(params=OBJECTS.keys())
def seo(request) -> tuple[models.Model, str]:
    """An object of each kind with an SEO tab, and the URL of that tab."""
    create, url_name = OBJECTS[request.param]
    obj = create()
    return obj, reverse(url_name, kwargs={"id": obj.id})


def page_title(client: Client, obj: models.Model) -> str:
    """Return the text of the ``<title>`` of the object's shop page."""
    html = client.get(obj.get_absolute_url()).content.decode()
    return re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", html, re.S).group(1)).strip()


def test_saves_without_a_meta_title_and_the_shop_page_shows_the_name(manager, seo):
    obj, url = seo

    response = manager.post(url, {"meta_title": "", "meta_description": "", "meta_keywords": ""})

    assert response.status_code == 302, response.context["form"].errors
    obj.refresh_from_db()
    assert obj.meta_title == ""
    assert page_title(manager, obj).startswith(f"{obj.name} |")


def test_a_meta_title_of_100_characters_is_stored(manager, seo):
    obj, url = seo

    manager.post(url, {"meta_title": "A" * 100})

    obj.refresh_from_db()
    assert obj.meta_title == "A" * 100


def test_a_meta_title_of_101_characters_is_refused(manager, seo):
    obj, url = seo

    response = manager.post(url, {"meta_title": "A" * 101})

    obj.refresh_from_db()
    assert obj.meta_title != "A" * 101
    assert "meta_title" in response.context["form"].errors


def test_fields_come_in_the_order_title_description_keywords(manager, seo):
    _, url = seo

    html = manager.get(url).content.decode()

    names = re.findall(r'name="(meta_title|meta_description|meta_keywords)"', html)
    assert names == ["meta_title", "meta_description", "meta_keywords"]


def test_the_three_seo_tabs_render_their_fields_alike(manager):
    """The same partial renders all three tabs: the meta title field looks the same everywhere."""
    labels = []
    for create, url_name in OBJECTS.values():
        html = manager.get(reverse(url_name, kwargs={"id": create().id})).content.decode()
        field = re.search(r'<div id="div_id_meta_title".*?</label>', html, re.S).group(0)
        labels.append(re.sub(r"\s+", " ", field))
    assert labels[0] == labels[1] == labels[2]


def test_a_variant_without_own_meta_title_falls_back_to_its_name(shop):
    """A variant that takes its parent's empty meta title gets its own name, not an empty title."""
    parent = Product.objects.create(
        name="Lamp", slug="lamp", active=True, sub_type=PRODUCT_WITH_VARIANTS, meta_title=""
    )
    variant = Product.objects.create(
        name="Red lamp", slug="red-lamp", active=True, sub_type=VARIANT, parent=parent, active_name=True
    )

    assert variant.get_meta_title() == "Red lamp"

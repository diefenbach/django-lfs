"""The cart page: its items with their chosen properties."""

import re

import pytest
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.urls import reverse

from lfs.cart.models import CartItem
from lfs.catalog.models import GroupsPropertiesRelation, Product, Property, PropertyGroup, PropertyOption
from lfs.catalog.settings import CONFIGURABLE_PRODUCT, PROPERTY_NUMBER_FIELD, PROPERTY_SELECT_FIELD


def _text(html: str) -> str:
    """Return the text of an HTML snippet, its whitespace collapsed."""
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


@pytest.fixture
def stain_client(client, db, settings):
    """A visitor with a configured gate in the cart: width 1.25 m and the stain Mahagoni for 12 EUR more."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Site.objects.update_or_create(id=settings.SITE_ID, defaults={"domain": "shop.example", "name": "shop"})
    gate = Product.objects.create(
        name="Gartentor", slug="gartentor", sub_type=CONFIGURABLE_PRODUCT, active=True, price=100
    )
    group = PropertyGroup.objects.create(name="Gartentore")
    group.products.add(gate)
    width = Property.objects.create(
        name="Breite",
        title="Breite",
        type=PROPERTY_NUMBER_FIELD,
        configurable=True,
        unit="m",
        unit_min=0.6,
        unit_max=1.6,
        unit_step=0.01,
        decimal_places=2,
    )
    stain = Property.objects.create(
        name="Lasur", title="Lasur", type=PROPERTY_SELECT_FIELD, configurable=True, display_price=True
    )
    PropertyOption.objects.create(property=stain, name="Kiefer", price=0, position=1)
    mahagoni = PropertyOption.objects.create(property=stain, name="Mahagoni", price=12, position=2)
    GroupsPropertiesRelation.objects.create(group=group, property=width, position=1)
    GroupsPropertiesRelation.objects.create(group=group, property=stain, position=2)
    client.post(
        reverse("lfs_add_to_cart"),
        {
            "action": "add-to-cart",
            "product_id": gate.id,
            "quantity": 1,
            f"property-{group.id}-{width.id}": "1.25",
            f"property-{group.id}-{stain.id}": str(mahagoni.id),
        },
    )
    return client


def _item_properties(html: str) -> dict[str, str]:
    """Return the chosen properties of the cart's item: name → value with unit and surcharge, as text."""
    [listing] = re.findall(r'<dl class="item-properties">(.*?)</dl>', html, re.S)
    return {_text(dt): _text(dd) for dt, dd in re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", listing, re.S)}


def test_cart_lists_the_chosen_properties_with_unit_and_surcharge(stain_client):
    """The properties stood as "Lasur: Mahagoni (12,00 EUR)" in running text; a surcharge read like a price."""
    properties = _item_properties(stain_client.get(reverse("lfs_cart")).content.decode())

    assert properties["Breite"] == "1.25 m"
    assert properties["Lasur"].startswith("Mahagoni +12.00")


def test_cart_shows_no_surcharge_of_nothing(stain_client):
    """An option without surcharge showed "(0,00 EUR)" behind its name."""
    item = CartItem.objects.get()
    stain = Property.objects.get(name="Lasur")
    item.properties.filter(property=stain).update(value=str(PropertyOption.objects.get(name="Kiefer").id))

    properties = _item_properties(stain_client.get(reverse("lfs_cart")).content.decode())

    assert properties["Lasur"] == "Kiefer"

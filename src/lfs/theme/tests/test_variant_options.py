"""The buttons of the variant properties mark the options that lead to a variant which is not deliverable, so a visitor does not pick
a length only to read "not deliverable" afterwards."""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils.html import strip_tags
from django.utils import translation

from lfs.catalog.models import Product, ProductPropertyValue, Property, PropertyGroup, PropertyOption
from lfs.catalog.settings import (
    PRODUCT_WITH_VARIANTS,
    PROPERTY_SELECT_FIELD,
    PROPERTY_VALUE_TYPE_VARIANT,
    SELECT,
    VARIANT,
)


def slug(length: str, width: str) -> str:
    """The slug of the variant of ``length`` and ``width``, e.g. "diele-244-145"."""
    return f"diele-{length.split()[0].replace(',', '')}-{width.split()[0]}"


@pytest.fixture
def board(db):
    """A deck board with variants for every length and width; 2,44 m × 145 mm is not deliverable."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    board = Product.objects.create(
        name="Terrassendiele",
        slug="diele",
        active=True,
        price=20,
        sub_type=PRODUCT_WITH_VARIANTS,
        variants_display_type=SELECT,
    )
    group = PropertyGroup.objects.create(name="Diele")
    group.products.add(board)
    length = Property.objects.create(name="Länge", title="Länge", type=PROPERTY_SELECT_FIELD, variants=True)
    width = Property.objects.create(name="Breite", title="Breite", type=PROPERTY_SELECT_FIELD, variants=True)
    group.properties.add(length, width)
    lengths = [PropertyOption.objects.create(property=length, name=name) for name in ("2,15 m", "2,44 m")]
    widths = [PropertyOption.objects.create(property=width, name=name) for name in ("120 mm", "145 mm")]
    position = 0
    for l_option in lengths:
        for w_option in widths:
            variant = Product.objects.create(
                slug=slug(l_option.name, w_option.name),
                sub_type=VARIANT,
                parent=board,
                active=True,
                variant_position=position,
                price=20,
                deliverable=(l_option.name, w_option.name) != ("2,44 m", "145 mm"),
            )
            position += 1
            for prop, option in ((length, l_option), (width, w_option)):
                ProductPropertyValue.objects.create(
                    product=variant,
                    property=prop,
                    property_group=group,
                    value=str(option.id),
                    type=PROPERTY_VALUE_TYPE_VARIANT,
                )
    board.default_variant = Product.objects.get(variant_position=0, parent=board)
    board.save()
    return board


def fieldsets(html: str) -> list[list[tuple[str, str]]]:
    """The buttons of each variant property: the attributes of a button's radio and its visible or read-out text."""
    result = []
    for body in re.findall(r'<fieldset class="property-options">(.*?)</fieldset>', html, re.S):
        labels = re.findall(r"<label[^>]*>\s*<input([^>]*)>(.*?)</label>", body, re.S)
        result.append([(radio, " ".join(strip_tags(text).split())) for radio, text in labels])
    return result


def options(client, slug: str) -> dict[str, list[str]]:
    """The options of each variant property on the product page of ``slug``, as their texts, by the radios' name."""
    with translation.override("de"):
        html = client.get(reverse("lfs_product", kwargs={"slug": slug})).content.decode()
    return {
        re.search(r'name="([^"]+)"', buttons[0][0]).group(1): [text for _, text in buttons]
        for buttons in fieldsets(html)
    }


def test_option_leading_to_a_variant_that_is_not_deliverable_is_marked(client, board):
    """From 2,44 m × 120 mm the width 145 mm leads to the variant that is not deliverable."""
    texts = [text for texts in options(client, slug("2,44 m", "120 mm")).values() for text in texts]

    assert "145 mm (Nicht lieferbar)" in texts
    assert "2,15 m" in texts and "120 mm" in texts


def test_option_leading_to_a_deliverable_variant_is_not_marked(client, board):
    """From 2,15 m × 120 mm both other options (2,44 m × 120 mm, 2,15 m × 145 mm) lead to deliverable variants."""
    texts = [text for texts in options(client, slug("2,15 m", "120 mm")).values() for text in texts]

    assert sorted(texts) == ["120 mm", "145 mm", "2,15 m", "2,44 m"]


def selected(client, slug: str) -> list[str]:
    """The text of the chosen option of each variant property on the product page of ``slug``."""
    html = client.get(reverse("lfs_product", kwargs={"slug": slug})).content.decode()
    return [text for buttons in fieldsets(html) for radio, text in buttons if "checked" in radio]


def test_the_parent_page_offers_and_preselects_only_active_variants_when_the_default_variant_is_inactive(client, board):
    """Bug: with the chosen default variant (2,15 m × 120 mm) inactive, the product page showed it anyway: its length
    was not offered (inactive variants are not), so nothing matched it, and its price was shown. The page must show
    the first deliverable active variant instead, 2,44 m × 120 mm, with its options selected."""
    Product.objects.filter(parent=board, slug__startswith="diele-215").update(active=False)

    offered = options(client, "diele")
    chosen = selected(client, "diele")

    assert sorted(chosen) == ["120 mm", "2,44 m"]
    assert sorted(text for texts in offered.values() for text in texts) == [
        "120 mm",
        "145 mm (Nicht lieferbar)",
        "2,44 m",
    ]

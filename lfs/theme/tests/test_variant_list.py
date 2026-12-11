"""Variant list of the product page: all variants, each with the properties that tell them apart."""

import re
from html.parser import HTMLParser

import pytest
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Product, ProductPropertyValue, Property, PropertyGroup, PropertyOption
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS, PROPERTY_SELECT_FIELD, PROPERTY_VALUE_TYPE_VARIANT, VARIANT


@pytest.fixture
def shirt(db):
    """A shirt in red and green, both of cotton."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True, price=10)
    group = PropertyGroup.objects.create(name="Shirts")
    group.products.set([shirt])
    colour = Property.objects.create(name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD, position=1)
    material = Property.objects.create(name="Material", title="Material", type=PROPERTY_SELECT_FIELD, position=2)
    cotton = PropertyOption.objects.create(name="Cotton", property=material)
    for position, name in enumerate(("Red", "Green")):
        variant = Product.objects.create(
            name=f"{name} shirt",
            slug=name.lower(),
            sub_type=VARIANT,
            parent=shirt,
            active=True,
            price=10 + position,
            variant_position=position,
        )
        for prop, option in ((colour, PropertyOption.objects.create(name=name, property=colour)), (material, cotton)):
            ProductPropertyValue.objects.create(
                product=variant,
                property=prop,
                property_group=group,
                value=str(option.pk),
                type=PROPERTY_VALUE_TYPE_VARIANT,
            )
    return shirt


def variant_list(client) -> str:
    """Return the variants box of the red shirt's page."""
    html = client.get(reverse("lfs_product", kwargs={"slug": "red"})).content.decode()
    start = html.index('class="variants"')
    return html[start : html.index("</form>", start)]


class Texts(HTMLParser):
    """Collects the text of each element with a given class, nested elements included."""

    def __init__(self, css_class: str) -> None:
        super().__init__()
        self.css_class = css_class
        self.depth = 0
        self.texts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "input":
            return
        if self.depth:
            self.depth += 1
        elif self.css_class in (dict(attrs).get("class") or "").split():
            self.depth = 1
            self.texts.append("")

    def handle_endtag(self, tag: str) -> None:
        if self.depth:
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.depth:
            self.texts[-1] += " " + data


def texts(html: str, css_class: str) -> list[str]:
    """Return the text of each element with the class ``css_class``, whitespace collapsed."""
    parser = Texts(css_class)
    parser.feed(html)
    return [" ".join(text.split()) for text in parser.texts]


def test_each_variant_shows_only_the_properties_that_tell_the_variants_apart(client, shirt):
    """A column per property made the box too wide; one that is the same for all variants tells nothing apart."""
    html = variant_list(client)

    assert texts(html, "variant-values") == ["Colour Red", "Colour Green"]
    assert texts(html, "variant-shared") == ["Material: Cotton"]


def test_the_variants_have_no_name_column_when_their_names_are_the_parents(client, shirt):
    """The name column repeated the product's title in every row."""
    html = variant_list(client)

    assert texts(html, "variant-head") == ["Colour Price"]


def test_a_variant_with_its_own_name_shows_it_below_its_values(client, shirt):
    """The name is a line in the row, not a column: the columns are for the properties."""
    Product.objects.filter(slug="red").update(active_name=True, name="%P in red")
    Product.objects.filter(slug="green").update(active_name=True)

    html = variant_list(client)

    assert texts(html, "variant-values") == ["Colour Red Shirt in red", "Colour Green Green shirt"]
    assert texts(html, "variant-name") == ["Shirt in red", "Green shirt"]
    assert texts(html, "variant-head") == ["Colour Price"]


def test_variants_without_an_own_name_show_no_name(client, shirt):
    assert texts(variant_list(client), "variant-name") == []


def test_a_variant_whose_own_name_is_the_parents_shows_no_name(client, shirt):
    """Repeating the product's title in a row tells nothing apart."""
    Product.objects.filter(slug="red").update(active_name=True, name="%P")
    Product.objects.filter(slug="green").update(active_name=True)

    html = variant_list(client)

    assert texts(html, "variant-values") == ["Colour Red", "Colour Green Green shirt"]


def test_the_shown_variant_is_checked_and_all_variants_can_be_chosen(client, shirt):
    html = variant_list(client)

    radios = re.findall(r'<input type="radio" class="variant[^"]*" name="variant_id" value="(\d+)"( checked)?', html)
    red, green = Product.objects.filter(parent=shirt).order_by("variant_position")
    assert radios == [(str(red.pk), " checked"), (str(green.pk), "")]


def test_the_variant_list_shows_no_template_comment(client, shirt):
    """A multi-line {# #} comment is not a comment in Django and showed up as text above the list."""
    assert "{#" not in variant_list(client)

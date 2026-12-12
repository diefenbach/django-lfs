"""Configurable product: each property is a labelled Bootstrap field; number fields show their unit and range."""

from html.parser import HTMLParser

import pytest
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import GroupsPropertiesRelation, Product, Property, PropertyGroup, PropertyOption
from lfs.catalog.settings import CONFIGURABLE_PRODUCT, PROPERTY_NUMBER_FIELD, PROPERTY_SELECT_FIELD

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


@pytest.fixture
def gate(db):
    """A configurable gate: the side it opens to (select) and its width in m between 0.6 and 1.6 (number)."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    gate = Product.objects.create(name="Gate", slug="gate", sub_type=CONFIGURABLE_PRODUCT, active=True, price=100)
    group = PropertyGroup.objects.create(name="Gates")
    group.products.add(gate)
    side = Property.objects.create(name="Side", title="Side", type=PROPERTY_SELECT_FIELD, configurable=True)
    PropertyOption.objects.create(property=side, name="left", position=1)
    PropertyOption.objects.create(property=side, name="right", position=2)
    width = Property.objects.create(
        name="Width",
        title="Width",
        type=PROPERTY_NUMBER_FIELD,
        configurable=True,
        unit="m",
        unit_min=0.6,
        unit_max=1.6,
        unit_step=0.01,
    )
    GroupsPropertiesRelation.objects.create(group=group, property=side, position=1)
    GroupsPropertiesRelation.objects.create(group=group, property=width, position=2)
    return gate


class Element:
    """A parsed element: tag, attributes, children and the text directly inside."""

    def __init__(self, tag: str, attrs: dict[str, str | None], parent: "Element | None") -> None:
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.children: list[Element] = []
        self.text = ""

    @property
    def classes(self) -> list[str]:
        """The element's CSS classes."""
        return (self.attrs.get("class") or "").split()

    def find_all(self, match) -> list["Element"]:
        """All descendants for which ``match`` is true, in document order."""
        found = []
        for child in self.children:
            if match(child):
                found.append(child)
            found.extend(child.find_all(match))
        return found

    def ancestor(self, css_class: str) -> "Element | None":
        """The nearest ancestor with ``css_class``."""
        node = self.parent
        while node is not None and css_class not in node.classes:
            node = node.parent
        return node


class Tree(HTMLParser):
    """Parses a page into ``Element``s."""

    def __init__(self) -> None:
        super().__init__()
        self.root = Element("root", {}, None)
        self.current = self.root

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        element = Element(tag, dict(attrs), self.current)
        self.current.children.append(element)
        if tag not in VOID:
            self.current = element

    def handle_endtag(self, tag: str) -> None:
        if tag not in VOID and self.current.parent is not None:
            self.current = self.current.parent

    def handle_data(self, data: str) -> None:
        self.current.text += data


def properties(client) -> Element:
    """The configurable properties of the gate's page."""
    tree = Tree()
    tree.feed(client.get(reverse("lfs_product", kwargs={"slug": "gate"})).content.decode())
    [box] = tree.root.find_all(lambda e: "cp-properties" in e.classes)
    return box


def field(box: Element, title: str) -> Element:
    """The select or input whose label reads ``title``."""
    [label] = box.find_all(lambda e: e.tag == "label" and e.text.strip() == title)
    [control] = box.find_all(lambda e: e.tag in ("select", "input") and e.attrs.get("id") == label.attrs.get("for"))
    return control


def test_each_label_belongs_to_its_field(client, gate):
    """A click on the name focuses the field, and screen readers read the name with it."""
    box = properties(client)

    assert field(box, "Side").attrs["name"].startswith("property-")
    assert field(box, "Width").attrs["name"].startswith("property-")


def test_fields_are_bootstrap_controls(client, gate):
    """Without the Bootstrap classes the browser shows small, unstyled boxes."""
    box = properties(client)

    assert "form-select" in field(box, "Side").classes
    assert "form-control" in field(box, "Width").classes


def test_number_field_shows_unit_inside_and_range_below(client, gate):
    """The unit stands in the field instead of the label; the range and the validation error belong to the field."""
    box = properties(client)
    width = field(box, "Width")

    group = width.ancestor("input-group")
    assert group is not None
    assert [e.text.strip() for e in group.find_all(lambda e: "input-group-text" in e.classes)] == ["m"]
    control = width.ancestor("property-control")
    [hint] = control.find_all(lambda e: "property-range-hint" in e.classes)
    assert hint.text.split() == ["0.60", "–", "1.60", "m"]
    # product.js shows the server's error in the .property-error of the field's .property-control.
    assert control.find_all(lambda e: "property-error" in e.classes)


def test_without_javascript_the_product_page_says_why_the_gate_was_not_added(client, gate):
    """The server sends the customer back to the product page with the reason as an error message; the page must
    show it as one."""
    width = field(properties(client), "Width").attrs["name"]

    response = client.post(
        reverse("lfs_add_to_cart"), {"action": "add-to-cart", "product_id": gate.pk, width: ""}, follow=True
    )

    tree = Tree()
    tree.feed(response.content.decode())
    [notice] = tree.root.find_all(lambda e: "shop-message" in e.classes)
    assert notice.text.strip() == "Width must be given."
    assert "alert-danger" in notice.classes


def test_the_product_page_shows_no_notice_without_a_message(client, gate):
    tree = Tree()
    tree.feed(client.get(reverse("lfs_product", kwargs={"slug": "gate"})).content.decode())

    assert not tree.root.find_all(lambda e: "shop-message" in e.classes)

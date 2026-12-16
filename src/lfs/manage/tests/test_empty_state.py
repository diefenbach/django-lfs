"""An area of the management without objects shows the same empty state everywhere: an icon, "Keine X" and, where
something can be added, one button "X hinzufügen", below the page's heading."""

from html.parser import HTMLParser

import pytest
from django.test import Client
from django.urls import reverse

from lfs.manage.tests.test_page_header import VOID_TAGS, header
from lfs.catalog.models import Product
from lfs.voucher.models import VoucherGroup

pytestmark = pytest.mark.django_db


@pytest.fixture
def german(settings) -> None:
    settings.LANGUAGE_CODE = "de"


# The pages an area shows when the shop has no objects of its kind (its menu item; for carts, customers and reviews,
# whose lists show their filter's empty result instead, and delivery times, as the test shop has one, the page of their
# own), and whether one can be added there.
EMPTY_AREAS = {
    "lfs_manage_actions": True,
    "lfs_manage_no_carts": False,
    "lfs_manage_categories": True,
    "lfs_manage_customer_taxes": True,
    "lfs_manage_no_customers": False,
    "lfs_no_delivery_times": True,
    "lfs_manage_discounts": True,
    "lfs_manage_manufacturers": True,
    "lfs_manage_pages": True,
    "lfs_manage_payment_methods": True,
    "lfs_manage_taxes": True,
    "lfs_manage_products": True,
    "lfs_manage_properties": True,
    "lfs_manage_property_groups": True,
    "lfs_manage_no_reviews": False,
    "lfs_manage_shipping": True,
    "lfs_manage_static_blocks": True,
    "lfs_manage_voucher_groups": True,
}


class _EmptyState(HTMLParser):
    """Collects the empty states of a page (``.lfs-empty-state``): their icons, heading and buttons."""

    def __init__(self) -> None:
        super().__init__()
        self.states: list[dict] = []
        self._depth = 0
        self._state_depth = 0
        self._in = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if tag not in VOID_TAGS:
            self._depth += 1
        if "lfs-empty-state" in classes:
            self._state_depth = self._depth
            self.states.append({"icons": [], "heading": "", "buttons": []})
        elif self._state_depth:
            if tag == "i":
                self.states[-1]["icons"] += classes
            elif tag == "h2":
                self._in = "heading"
            elif tag in ("a", "button"):
                self._in = "button"
                self.states[-1]["buttons"].append("")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("h2", "a", "button"):
            self._in = ""
        if self._depth == self._state_depth:
            self._state_depth = 0
        self._depth -= 1

    def handle_data(self, data: str) -> None:
        if self._in == "heading":
            self.states[-1]["heading"] += data
        elif self._in == "button":
            self.states[-1]["buttons"][-1] += data


def empty_states(html: str) -> list[dict]:
    parser = _EmptyState()
    parser.feed(html)
    for state in parser.states:
        state["heading"] = " ".join(state["heading"].split())
        state["buttons"] = [" ".join(b.split()) for b in state["buttons"]]
    return parser.states


@pytest.mark.parametrize("url_name", EMPTY_AREAS)
def test_an_empty_area_shows_the_same_empty_state(manager: Client, german, url_name: str):
    """The empty states said "No Pages Found", "No Static Blocks" and "Manufacturers", and offered "Create Your First
    …", "Add Your First Page", "Back to Management" or nothing; the glossary says "Keine X" and "X hinzufügen"."""
    html = manager.get(reverse(url_name), follow=True).content.decode()

    states = empty_states(html)
    assert len(states) == 1, states
    state = states[0]
    assert [i for i in state["icons"] if i.startswith("bi-")], state
    assert state["heading"].startswith("Keine "), state
    if EMPTY_AREAS[url_name]:
        assert len(state["buttons"]) == 1, state
        assert state["buttons"][0].endswith(" hinzufügen"), state
    else:
        assert state["buttons"] == [], state
    assert len(header(html).h1s) == 1


def test_a_voucher_group_without_vouchers_shows_the_empty_state(manager: Client, german, admin_user):
    """The vouchers tab showed a blue info box "Keine Gutscheine gefunden." instead of the empty state."""
    group = VoucherGroup.objects.create(name="Spring", creator=admin_user)

    html = manager.get(reverse("lfs_manage_voucher_group_vouchers", args=[group.id])).content.decode()

    states = empty_states(html)
    assert [s["heading"] for s in states] == ["Keine Gutscheine"]
    assert "alert-info" not in html


# The lists with a filter: the session key of their filter, their reset view, and the empty state's heading without
# and with a filter. The product list has none without a filter: an empty shop shows lfs_manage_no_products instead.
FILTERED_LISTS = {
    "lfs_manage_carts": ("cart-filters", "lfs_manage_reset_cart_filters", "Keine Warenkörbe"),
    "lfs_manage_customers": ("customer-filters", "lfs_reset_customer_filters", "Keine Kunden"),
    "lfs_manage_reviews": ("review-filters", "lfs_reset_review_filters", "Keine Bewertungen"),
    "lfs_manage_orders": ("order-filters", "lfs_manage_reset_order_filters", "Keine Bestellungen"),
    "lfs_manage_products_list": ("product-filters", "lfs_reset_product_filters_list", "Keine Produkte"),
}


def links(html: str) -> dict[str, str]:
    """Return the links of the page's empty state, text to ``href``."""

    class _Links(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.links: dict[str, str] = {}
            self._depth = 0
            self._state_depth = 0
            self._href: str | None = None
            self._text = ""

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            attributes = dict(attrs)
            if tag not in VOID_TAGS:
                self._depth += 1
            if "lfs-empty-state" in (attributes.get("class") or "").split():
                self._state_depth = self._depth
            elif self._state_depth and tag == "a":
                self._href, self._text = attributes.get("href") or "", ""

        def handle_endtag(self, tag: str) -> None:
            if tag == "a" and self._href is not None:
                self.links[" ".join(self._text.split())] = self._href
                self._href = None
            if self._depth == self._state_depth:
                self._state_depth = 0
            self._depth -= 1

        def handle_data(self, data: str) -> None:
            if self._href is not None:
                self._text += data

    parser = _Links()
    parser.feed(html)
    return parser.links


@pytest.mark.parametrize("url_name", FILTERED_LISTS)
def test_a_filter_without_matches_shows_the_empty_state_with_reset(manager: Client, german, url_name: str):
    """The lists showed a card of their own when the filter matched nothing (carts, customers and reviews with a
    heading "Keine X gefunden" outside the shared empty state); the filtered state must offer to reset the filter."""
    session_key, reset_view, _ = FILTERED_LISTS[url_name]
    Product.objects.create(name="Shirt", slug="shirt")
    session = manager.session
    session[session_key] = {"name": "matches-nothing"}
    session.save()

    html = manager.get(reverse(url_name)).content.decode()

    states = empty_states(html)
    assert len(states) == 1, states
    assert states[0]["heading"].startswith("Keine "), states
    assert links(html) == {"Filter zurücksetzen": reverse(reset_view)}


@pytest.mark.parametrize("url_name", [name for name in FILTERED_LISTS if name != "lfs_manage_products_list"])
def test_an_empty_list_without_filter_offers_no_reset(manager: Client, german, url_name: str):
    """Without a filter, an empty list said that no entry matched the filter and offered to reset it."""
    html = manager.get(reverse(url_name)).content.decode()

    states = empty_states(html)
    assert [s["heading"] for s in states] == [FILTERED_LISTS[url_name][2]]
    assert links(html) == {}

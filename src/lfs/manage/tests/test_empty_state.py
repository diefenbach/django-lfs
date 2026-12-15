"""An area of the management without objects shows the same empty state everywhere: an icon, "Keine X" and, where
something can be added, one button "X hinzufügen", below the page's heading."""

from html.parser import HTMLParser

import pytest
from django.test import Client
from django.urls import reverse

from lfs.manage.tests.test_page_header import VOID_TAGS, header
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

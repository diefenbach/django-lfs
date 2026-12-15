"""The German management uses one word for each thing, as the glossary of docs/user/management says: "Versandart"
and "Zahlungsart", "Produktsteuer" and "Kundensteuer", "Herausgestellte Produkte", "… wurde hinzugefügt.", and each
menu item is named like the root of its page's breadcrumb.

The default theme (installed before lfs.core) translates some of the same English texts differently for the shop,
so these pages also show that the management's own wording wins.
"""

import re

import pytest
from django.test import Client
from django.urls import reverse

from lfs.customer_tax.models import CustomerTax
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod
from lfs.voucher.models import VoucherGroup

pytestmark = pytest.mark.django_db

OLD_TERMS = ("Lieferart", "Zahlungsweise", "Bezahlmethode", "Mehrwertsteuer", "MwSt. Produkt", "MwSt. Kunden")


def text(fragment: str) -> str:
    """Return the text of an HTML fragment, tags removed and whitespace collapsed."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).strip()


def breadcrumb_root(html: str) -> str:
    """Return the text of the first breadcrumb item of a page's heading."""
    heading = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S).group(1)
    return text(re.search(r'class="breadcrumb-item[^"]*"[^>]*>(.*?)</(?:a|span)>', heading, re.S).group(1))


def menu_items(html: str) -> dict[str, str]:
    """Return the items of the management's menu by their link."""
    return {href: text(label) for href, label in re.findall(r'class="dropdown-item" href="([^"]+)">(.*?)</a>', html)}


@pytest.fixture
def german(settings) -> None:
    settings.LANGUAGE_CODE = "de"


@pytest.fixture
def one_of_each(admin_user) -> None:
    """Create one object for each area whose page shows the empty state instead of a breadcrumb without one."""
    ShippingMethod.objects.create(name="Courier", active=True)
    PaymentMethod.objects.create(name="Invoice", active=True)
    VoucherGroup.objects.create(name="Spring", creator=admin_user)


@pytest.mark.parametrize(
    "url_name",
    [
        "lfs_manage_shipping",
        "lfs_manage_payment_methods",
        "lfs_manage_shop_data",
        "lfs_manage_voucher_groups",
        "lfs_manage_tools",
    ],
)
def test_the_menu_item_is_named_like_the_root_of_the_pages_breadcrumb(
    manager: Client, german, one_of_each, url_name: str
):
    menu_link = reverse(url_name)
    response = manager.get(menu_link, follow=True)

    content = response.content.decode()
    assert menu_items(content)[menu_link] == breadcrumb_root(content)


def test_the_menu_uses_the_glossary_terms(manager: Client, german):
    content = manager.get(reverse("lfs_manage_dashboard")).content.decode()

    items = set(menu_items(content).values())
    for term in (
        "Versandarten",
        "Zahlungsarten",
        "Produktsteuern",
        "Kundensteuern",
        "Herausgestellte Produkte",
        "Shop-Einstellungen",
        "Gutscheingruppen",
        "Werkzeuge",
    ):
        assert term in items
    assert not [item for item in items if any(old in item for old in OLD_TERMS)]


@pytest.mark.parametrize(
    "model, url_name, singular, plural",
    [
        (ShippingMethod, "lfs_manage_shipping_method", "Versandart", "Versandarten"),
        (PaymentMethod, "lfs_manage_payment_method", "Zahlungsart", "Zahlungsarten"),
    ],
)
def test_shipping_and_payment_method_pages_say_versandart_and_zahlungsart(
    manager: Client, german, model, url_name: str, singular: str, plural: str
):
    method = model.objects.create(name="Standard", active=True)

    content = manager.get(reverse(url_name, args=[method.id])).content.decode()

    assert breadcrumb_root(content) == plural
    assert f"{singular} hinzufügen" in content
    assert f"{singular} löschen" in content
    assert not [old for old in OLD_TERMS if old in content]


def test_the_delete_dialog_of_a_customer_tax_says_kundensteuer_in_the_singular(manager: Client, german):
    tax = CustomerTax.objects.create(rate=7)

    content = manager.get(reverse("lfs_manage_delete_customer_tax_confirm", args=[tax.id])).content.decode()

    assert "Wollen Sie diese Kundensteuer wirklich löschen?" in content
    assert "Mehrwertsteuer" not in content


@pytest.mark.parametrize(
    "add_url, data, message",
    [
        ("lfs_manage_add_shipping_method", {"name": "Courier"}, "Versandart wurde hinzugefügt."),
        ("lfs_manage_add_payment_method", {"name": "Invoice"}, "Zahlungsart wurde hinzugefügt."),
        ("lfs_manage_add_tax", {"create-rate": "19"}, "Produktsteuer wurde hinzugefügt."),
    ],
)
def test_adding_says_wurde_hinzugefuegt(manager: Client, german, add_url: str, data: dict[str, str], message: str):
    response = manager.post(reverse(add_url), data, HTTP_HX_REQUEST="true")

    assert message in manager.get(response["HX-Redirect"], follow=True).content.decode()


def test_the_portlet_palette_says_herausgestellte_produkte_not_the_themes_empfohlene_produkte(manager: Client, german):
    content = manager.get(reverse("lfs_manage_shop_portlets")).content.decode()

    assert "Herausgestellte Produkte" in content
    assert "Empfohlene Produkte" not in content

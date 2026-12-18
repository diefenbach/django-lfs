"""The management's main menu (base.html): its groups in a fixed order and their items in alphabetical order of the
active language, so the menu reads well in every language.

Each item is named like the root of its page's breadcrumb (the ``section`` of the page header).
"""

import unicodedata
from typing import TypedDict

from django.urls import reverse
from django.utils.functional import Promise
from django.utils.translation import pgettext_lazy


class MenuItem(TypedDict):
    """An entry of a menu group: its label in the active language and its URL."""

    label: str
    url: str


class MenuGroup(TypedDict):
    """A dropdown of the menu: its label, an id for its toggle and its items."""

    id: str
    label: str
    items: list[MenuItem]


# The groups follow the work of a shop: the catalog, then selling and marketing it, the content around it, the shop's
# settings and the system. Within a group the items are sorted by their translated labels (menu()).
GROUPS: list[tuple[str, Promise, list[tuple[Promise, str]]]] = [
    (
        "catalog",
        pgettext_lazy("manage", "Catalog"),
        [
            (pgettext_lazy("manage", "Categories"), "lfs_manage_categories"),
            (pgettext_lazy("manage", "Products"), "lfs_manage_products"),
            (pgettext_lazy("manage", "Product overview"), "lfs_manage_products_list"),
            (pgettext_lazy("manage", "Manufacturers"), "lfs_manage_manufacturers"),
            (pgettext_lazy("manage", "Properties"), "lfs_manage_properties"),
            (pgettext_lazy("manage", "Property groups"), "lfs_manage_property_groups"),
        ],
    ),
    (
        "sales",
        pgettext_lazy("manage", "Sales"),
        [
            (pgettext_lazy("manage", "Orders"), "lfs_manage_orders"),
            (pgettext_lazy("manage", "Customers"), "lfs_manage_customers"),
            (pgettext_lazy("manage", "Carts"), "lfs_manage_carts"),
            (pgettext_lazy("manage", "Reviews"), "lfs_manage_reviews"),
            (pgettext_lazy("manage", "Rating mails"), "lfs_manage_rating_mails"),
        ],
    ),
    (
        "marketing",
        pgettext_lazy("manage", "Marketing"),
        [
            (pgettext_lazy("manage", "Featured products"), "lfs_manage_featured"),
            (pgettext_lazy("manage", "Topsellers"), "lfs_manage_topseller"),
            (pgettext_lazy("manage", "Voucher groups"), "lfs_manage_voucher_groups"),
            (pgettext_lazy("manage", "Discounts"), "lfs_manage_discounts"),
            (pgettext_lazy("manage", "Back-in-stock notifications"), "lfs_manage_back_in_stock"),
        ],
    ),
    (
        "content",
        pgettext_lazy("manage", "Content"),
        [
            (pgettext_lazy("manage", "Pages"), "lfs_manage_pages"),
            (pgettext_lazy("manage", "Static blocks"), "lfs_manage_static_blocks"),
            (pgettext_lazy("manage", "Images"), "lfs_manage_images_list"),
        ],
    ),
    (
        "shop",
        pgettext_lazy("manage", "Shop"),
        [
            (pgettext_lazy("manage", "Shop settings"), "lfs_manage_shop_data"),
            (pgettext_lazy("manage", "Actions"), "lfs_manage_actions"),
            (pgettext_lazy("manage", "Delivery times"), "lfs_manage_delivery_times"),
            (pgettext_lazy("manage", "Payment methods"), "lfs_manage_payment_methods"),
            (pgettext_lazy("manage", "Shipping methods"), "lfs_manage_shipping"),
            (pgettext_lazy("manage", "Product taxes"), "lfs_manage_taxes"),
            (pgettext_lazy("manage", "Customer taxes"), "lfs_manage_customer_taxes"),
        ],
    ),
    (
        "system",
        pgettext_lazy("manage", "System"),
        [
            (pgettext_lazy("manage", "Tools"), "lfs_manage_tools"),
            (pgettext_lazy("manage", "Environment"), "lfs_manage_environment"),
        ],
    ),
]


def _sort_key(label: str) -> str:
    """Sort umlauts and accented letters with their base letter ("Übersicht" with "U"), ignoring case."""
    decomposed = unicodedata.normalize("NFKD", label.replace("ß", "ss"))
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def menu() -> list[MenuGroup]:
    """Return the groups of the main menu with their items in the active language."""
    groups: list[MenuGroup] = []
    for group_id, label, entries in GROUPS:
        items = [MenuItem(label=str(item_label), url=reverse(url_name)) for item_label, url_name in entries]
        items.sort(key=lambda item: _sort_key(item["label"]))
        groups.append(MenuGroup(id=group_id, label=str(label), items=items))
    return groups

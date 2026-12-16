"""The management's main menu groups what belongs together, in a fixed order of groups, with the items of each group in
alphabetical order of the management's language, and no item named like its group."""

import re

import pytest
from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db


def text(fragment: str) -> str:
    """Return the text of an HTML fragment, tags removed and whitespace collapsed."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).strip()


def _groups(html: str) -> dict[str, list[str]]:
    """Return the labels of the menu's items by the label of their group, in the order they are shown."""
    groups = re.findall(r'dropdown-toggle"[^>]*>(.*?)</a>\s*<ul class="dropdown-menu"[^>]*>(.*?)</ul>', html, re.S)
    return {
        text(label): [text(item) for item in re.findall(r"<a [^>]*>(.*?)</a>", items, re.S)] for label, items in groups
    }


def _sort_key(label: str) -> str:
    return label.casefold().replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("ß", "ss")


@pytest.mark.parametrize("language", ["de", "en"])
def test_menu_items_are_in_alphabetical_order_within_each_group(manager: Client, settings, language: str):
    """The shop menu was sorted by the English names and looked random in German."""
    settings.LANGUAGE_CODE = language

    groups = _groups(manager.get(reverse("lfs_manage_dashboard")).content.decode())

    assert groups
    for items in groups.values():
        assert items == sorted(items, key=_sort_key)


@pytest.mark.parametrize("language", ["de", "en"])
def test_no_menu_item_repeats_the_name_of_its_group(manager: Client, settings, language: str):
    """ "Kunden › Kunden", "Eigenschaften › Eigenschaften" and "Werkzeuge › Werkzeuge" said nothing about the item."""
    settings.LANGUAGE_CODE = language

    groups = _groups(manager.get(reverse("lfs_manage_dashboard")).content.decode())

    assert [(group, items) for group, items in groups.items() if group in items] == []


def test_menu_groups_what_belongs_together(manager: Client):
    """Manufacturers were under "Shop" instead of with the products, the images of the texts were with the products
    instead of with the pages and static blocks that use them, and the reviews and their rating mails were in two
    different groups."""
    html = manager.get(reverse("lfs_manage_dashboard")).content.decode()
    group_of = {
        href: group
        for group, items in re.findall(
            r'dropdown-toggle"[^>]*>(.*?)</a>\s*<ul class="dropdown-menu"[^>]*>(.*?)</ul>', html, re.S
        )
        for href in re.findall(r'href="([^"]+)"', items)
    }

    products = group_of[reverse("lfs_manage_products")]
    assert group_of[reverse("lfs_manage_manufacturers")] == products
    assert group_of[reverse("lfs_manage_images_list")] == group_of[reverse("lfs_manage_pages")]
    assert group_of[reverse("lfs_manage_static_blocks")] == group_of[reverse("lfs_manage_pages")]
    assert group_of[reverse("lfs_manage_rating_mails")] == group_of[reverse("lfs_manage_reviews")]

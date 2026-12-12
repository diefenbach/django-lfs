"""Every entry of the management menu ends on a full management page, also in an empty shop: an area without objects
must not send the browser to the content of a modal, which shows as an unstyled page without the layout."""

import re
from pathlib import Path

import pytest
from django.test import Client
from django.urls import reverse

import lfs.manage

BASE_TEMPLATE = Path(lfs.manage.__file__).parent / "templates" / "manage" / "base.html"
MENU_ENTRIES = sorted(set(re.findall(r"""\{% url ['"](lfs_manage_\w+)['"] %\}""", BASE_TEMPLATE.read_text())))


def test_menu_entries_are_found_in_the_navigation():
    """Guards the parsing below: without entries the parametrized test would pass by testing nothing."""
    assert "lfs_manage_properties" in MENU_ENTRIES
    assert "lfs_manage_pages" in MENU_ENTRIES


@pytest.mark.django_db
@pytest.mark.parametrize("url_name", MENU_ENTRIES)
def test_menu_entry_ends_on_a_full_management_page_in_an_empty_shop(manager: Client, url_name: str):
    response = manager.get(reverse(url_name), follow=True)

    content = response.content.decode()
    assert response.status_code == 200
    assert "<html" in content
    assert "lfs/manage/css/main.css" in content

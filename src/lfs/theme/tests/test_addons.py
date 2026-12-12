"""Optional add-ons: their markup appears only when they are installed, and pages render without them."""

import pytest
from django.core.management import call_command
from django.urls import reverse


@pytest.fixture
def shop(db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


def test_home_page_renders_without_any_optional_add_on(client, shop):
    html = client.get(reverse("lfs_shop_view")).content.decode()
    assert "lfs_cookie_consent" not in html
    assert "lfs_gtm" not in html
    assert "swiper" not in html

"""The shop model: its notification addresses, meta tags with the <name> placeholder and its default country.

The default country is cached; the management clears the cache when the shop is changed (signal shop_changed)."""

import pytest
from django.core.cache import cache
from django.core.management import call_command

from lfs.core.models import Country, Shop

pytestmark = pytest.mark.django_db


@pytest.fixture
def shop():
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    return Shop.objects.get()


@pytest.mark.parametrize(
    "value",
    [
        "john@doe.com, jane@doe.com",
        "john@doe.com\njane@doe.com",
        "john@doe.com\r\njane@doe.com",
        "john@doe.com,,,,\n\n\n\njane@doe.com",
        " john@doe.com,\njane@doe.com\n",
    ],
)
def test_notification_emails_are_split_at_commas_and_line_breaks(shop, value):
    shop.notification_emails = value

    assert shop.get_notification_emails() == ["john@doe.com", "jane@doe.com"]


@pytest.mark.parametrize("field", ["meta_title", "meta_keywords", "meta_description"])
@pytest.mark.parametrize(
    "value, expected",
    [
        ("", ""),
        ("John Doe", "John Doe"),
        ("<name> - John Doe", "LFS - John Doe"),
        ("<name> - x - <name>", "LFS - x - LFS"),
    ],
)
def test_meta_tags_replace_the_name_placeholder_by_the_shop_name(shop, field, value, expected):
    setattr(shop, field, value)

    assert getattr(shop, "get_" + field)() == expected


def test_the_default_country_is_the_one_the_shop_has_set(shop):
    shop.default_country = Country.objects.get(code="at")

    assert shop.get_default_country().code == "at"

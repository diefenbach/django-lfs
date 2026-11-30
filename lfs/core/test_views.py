"""The shop's start page and robots.txt."""

import pytest
from django.core.cache import cache
from django.core.management import call_command

from lfs.core.models import Shop

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def shop():
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


def test_the_start_page_shows_the_shop(client):
    response = client.get("/")

    assert response.context["shop"] == Shop.objects.get()
    assert [t.name for t in response.templates][0] == "lfs/shop/shop.html"


def test_robots_txt_is_plain_text(client):
    response = client.get("/robots.txt")

    assert response["Content-Type"].startswith("text/plain")
    assert [t.name for t in response.templates] == ["lfs/shop/robots.txt"]

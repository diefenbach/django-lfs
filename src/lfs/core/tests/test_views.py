"""The shop's start page and robots.txt."""

import pytest

from lfs.core.models import Shop

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


def test_the_start_page_shows_the_shop(client):
    response = client.get("/")

    assert response.context["shop"] == Shop.objects.get()
    assert [t.name for t in response.templates][0] == "lfs/shop/shop.html"


def test_robots_txt_is_plain_text(client):
    response = client.get("/robots.txt")

    assert response["Content-Type"].startswith("text/plain")
    assert [t.name for t in response.templates] == ["lfs/shop/robots.txt"]


def crawlable(robots: str, path: str) -> bool:
    """Whether a search engine may fetch ``path``: the longest matching Allow or Disallow rule wins, Allow on a tie."""
    rules = []
    for line in robots.splitlines():
        kind, _, pattern = line.partition(":")
        pattern = pattern.strip()
        if kind in ("Allow", "Disallow") and pattern:
            matches = path == pattern[:-1] if pattern.endswith("$") else path.startswith(pattern)
            if matches:
                rules.append((len(pattern), kind == "Allow"))
    return max(rules, default=(0, True))[1]


def test_robots_txt_lets_search_engines_fetch_the_review_form_but_not_the_cart(client):
    """A disallowed URL is never fetched, so its noindex is never seen and the bare URL gets indexed anyway."""
    robots = client.get("/robots.txt").content.decode()

    assert crawlable(robots, "/reviews/add/12/345/")
    assert not crawlable(robots, "/cart/")
    assert not crawlable(robots, "/reviews/")

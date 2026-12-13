"""The shop's information pages: a page by its slug (only when active, never the root page), the overview of the
pages in the navigation, their meta tags and where their portlets come from. The root page is the page with the empty
slug, whatever its id; a shop without one still shows its pages."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs.core.utils import get_default_shop
from lfs.page.models import Page

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def root(shop):
    """LFS's default shop with its root page, as lfs_init creates it but not with the id 1, as after an import."""
    return Page.objects.create(id=7, title="Root", slug="", active=True, exclude_from_navigation=True)


def page(client, slug):
    return client.get(reverse("lfs_page_view", kwargs={"slug": slug}))


class TestPageView:
    def test_an_active_page_shows_its_text(self, client):
        Page.objects.create(title="Imprint", slug="imprint", active=True, body="<p>Acme Ltd.</p>")

        response = page(client, "imprint")

        assert response.context["page"].title == "Imprint"
        assert "<p>Acme Ltd.</p>" in response.content.decode()

    def test_an_inactive_page_is_404_except_for_a_superuser(self, client):
        Page.objects.create(title="Draft", slug="draft", active=False)

        assert page(client, "draft").status_code == 404
        client.force_login(User.objects.create_superuser("admin", "admin@example.com", "x"))
        assert page(client, "draft").context["page"].title == "Draft"

    def test_the_root_page_and_an_unknown_slug_are_404(self, client):
        assert page(client, "").status_code == 404
        assert page(client, "nothing").status_code == 404

    def test_a_page_with_the_id_1_is_shown_like_any_other(self, client):
        Page.objects.create(id=1, title="Imprint", slug="imprint", active=True)

        assert page(client, "imprint").context["page"].title == "Imprint"

    def test_a_shop_without_root_page_shows_its_pages_with_the_portlets_of_the_shop(self, client, root):
        root.delete()
        imprint = Page.objects.create(title="Imprint", slug="imprint", active=True)

        assert page(client, "imprint").context["page"] == imprint
        assert imprint.get_parent_for_portlets() == get_default_shop()


def test_the_overview_lists_the_active_pages_of_the_navigation_by_position(client):
    Page.objects.create(title="Terms", slug="terms", active=True, position=2)
    Page.objects.create(title="Imprint", slug="imprint", active=True, position=1)
    Page.objects.create(title="Draft", slug="draft", active=False)
    Page.objects.create(title="Hidden", slug="hidden", active=True, exclude_from_navigation=True)

    response = client.get(reverse("lfs_pages"))

    assert [p.title for p in response.context["pages"]] == ["Imprint", "Terms"]
    assert response.context["page"].slug == ""


def test_the_overview_of_a_shop_without_root_page_lists_its_pages(client, root):
    root.delete()
    Page.objects.create(title="Imprint", slug="imprint", active=True)

    response = client.get(reverse("lfs_pages"))

    assert [p.title for p in response.context["pages"]] == ["Imprint"]
    assert response.context["page"] is None


@pytest.mark.parametrize(
    "field, value, expected",
    [
        ("meta_title", "<title> - Shop", "Imprint - Shop"),
        ("meta_keywords", "<title>, <short-text>", "Imprint, Who we are"),
        ("meta_description", "<short-text>", "Who we are"),
    ],
)
def test_meta_tags_replace_the_placeholders(field, value, expected):
    imprint = Page(title="Imprint", slug="imprint", short_text="Who we are", **{field: value})

    assert getattr(imprint, "get_" + field)() == expected


def test_a_page_inherits_the_portlets_of_the_root_page_and_that_of_the_shop(root):
    imprint = Page.objects.create(title="Imprint", slug="imprint", active=True)

    assert imprint.get_parent_for_portlets() == root
    assert root.get_parent_for_portlets() == get_default_shop()

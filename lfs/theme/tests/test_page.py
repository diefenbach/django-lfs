"""Information pages (AGB, Impressum, ...): Open Graph tags."""

from django.urls import reverse

from lfs.theme.tests.test_category_page import head_meta


def test_page_has_title_type_and_the_share_card(client, page):
    response = client.get(reverse("lfs_page_view", kwargs={"slug": "terms"}))
    assert response.status_code == 200
    og = head_meta(response.content.decode())
    assert og["og:title"] == "Terms"
    assert og["og:type"] == "website"

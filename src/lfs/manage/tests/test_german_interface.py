"""The management interface speaks the shop's language: tab labels, breadcrumbs and form labels are translated."""

import re

import pytest
from django.urls import reverse
from reviews.models import Review

from lfs.cart.models import Cart
from lfs.catalog.models import Product


def nav_texts(html: str) -> list[str]:
    """Return the texts of the tab links and breadcrumb items of a page, whitespace collapsed."""
    found = re.findall(r'class="(?:nav-link|breadcrumb-item)[^"]*"[^>]*>(.*?)</(?:a|li|span)>', html, re.S)
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip() for text in found]


def test_category_tabs_and_breadcrumb_are_german(authenticated_client, category, settings):
    settings.LANGUAGE_CODE = "de"

    response = authenticated_client.get(reverse("lfs_manage_category", args=[category.pk]))

    texts = nav_texts(response.content.decode())
    for german in ("Daten", "Ansicht", "Produkte", "SEO", "Kategorien"):
        assert german in texts
    for english in ("Data", "View", "Seo", "Categories"):
        assert english not in texts
    assert "Verwaltung" not in texts


def test_category_tabs_stay_english_in_an_english_shop(authenticated_client, category, settings):
    settings.LANGUAGE_CODE = "en"

    response = authenticated_client.get(reverse("lfs_manage_category", args=[category.pk]))

    texts = nav_texts(response.content.decode())
    for english in ("Data", "View", "Products", "SEO", "Categories"):
        assert english in texts
    assert "Manage" not in texts


def test_product_form_labels_are_german(authenticated_client, settings):
    settings.LANGUAGE_CODE = "de"
    product = Product.objects.create(name="Apron", slug="apron", price=10)

    response = authenticated_client.get(reverse("lfs_manage_product_data", args=[product.pk]))

    content = response.content.decode()
    assert "Active base price" not in content
    assert "Grundpreis aktivieren" in content


def test_the_type_select_is_called_produktart_as_in_the_add_dialog(authenticated_client, settings):
    settings.LANGUAGE_CODE = "de"
    product = Product.objects.create(name="Apron", slug="apron", price=10)

    content = authenticated_client.get(reverse("lfs_manage_product_data", args=[product.pk])).content.decode()

    label = re.search(r'<label for="id_sub_type"[^>]*>(.*?)</label>', content, re.S).group(1)
    assert re.sub(r'<span class="asteriskField">\*</span>', "", label).strip() == "Produktart"


def test_catalog_menu_links_the_product_overview_in_german(authenticated_client, category, settings):
    settings.LANGUAGE_CODE = "de"

    content = authenticated_client.get(reverse("lfs_manage_category", args=[category.pk])).content.decode()

    assert f'href="{reverse("lfs_manage_products_list")}">Produktübersicht</a>' in content


def test_the_save_button_says_speichern_not_the_admins_sichern(authenticated_client, category, settings):
    """Django's admin, installed before LFS, translates "Save" as "Sichern"; the management and its docs say
    "Speichern"."""
    settings.LANGUAGE_CODE = "de"

    content = authenticated_client.get(reverse("lfs_manage_category", args=[category.pk])).content.decode()

    assert "Speichern" in content
    assert "Sichern" not in content


def _anonymous_review() -> Review:
    """Create a review without the reviewer's name."""
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    return Review.objects.create(content=lamp, user_name="", score=4, comment="Fine")


def test_a_review_without_a_name_is_anonym_in_the_list_sidebar_and_delete_dialog(authenticated_client, settings):
    settings.LANGUAGE_CODE = "de"
    anonymous = _anonymous_review()

    pages = [
        reverse("lfs_manage_reviews"),
        reverse("lfs_manage_review", args=[anonymous.id]),
        reverse("lfs_manage_delete_review_confirm", args=[anonymous.id]),
    ]

    for page in pages:
        content = authenticated_client.get(page).content.decode()
        assert "Anonym" in content, page
        assert "Anonymous" not in content, page


def _sidebar_object(kind: str, request: pytest.FixtureRequest) -> tuple[str, int | str]:
    """Create an object of the given kind and return the URL of its management page and what the sidebar names it
    by: the order number of an order, the id of the others."""
    if kind == "order":
        order = request.getfixturevalue("order")
        return reverse("lfs_manage_order", args=[order.id]), order.number or order.id
    if kind == "customer":
        customer = request.getfixturevalue("customer")
        return reverse("lfs_manage_customer", args=[customer.id]), customer.id
    if kind == "cart":
        cart = Cart.objects.create(session="session")
        return reverse("lfs_manage_cart", args=[cart.id]), cart.id
    review = _anonymous_review()
    return reverse("lfs_manage_review", args=[review.id]), review.id


@pytest.mark.parametrize(
    "kind, german",
    [("order", "Bestellnummer "), ("customer", "Kunde #"), ("cart", "Warenkorb #"), ("review", "Bewertung #")],
)
def test_the_sidebar_names_each_entry_in_german(authenticated_client, settings, request, kind, german):
    settings.LANGUAGE_CODE = "de"
    url, obj_id = _sidebar_object(kind, request)

    content = authenticated_client.get(url).content.decode()

    assert f"<strong>{german}{obj_id}</strong>" in content

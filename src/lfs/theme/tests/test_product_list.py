"""Product lists of categories and manufacturers load page by page (load_more.html, product_list.js) instead of showing
page numbers: a page opened by its address (?start=N) shows the pages before it too, a request of product_list.js
(header X-LFS-Product-List) gets the products of that page only, and the end of the list counts what was seen. The
search loads the same way, one page per address, with the shop's rows and columns per page."""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Category, Product
from lfs.core.models import Shop
from lfs.manufacturer.models import Manufacturer

pytestmark = pytest.mark.django_db

LIST_HEADER = {"X-LFS-Product-List": "1"}


@pytest.fixture
def fences():
    """Thirteen fences by Acme in the category Fences, two per page (seven pages), the cheapest first."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    acme = Manufacturer.objects.create(name="Acme", slug="acme", active_formats=True, product_rows=1, product_cols=2)
    category = Category.objects.create(
        name="Fences", slug="fences", active_formats=True, product_rows=1, product_cols=2
    )
    for i in range(13):
        product = Product.objects.create(
            name=f"Fence {i:02d}", slug=f"fence-{i}", active=True, price=i + 1, manufacturer=acme
        )
        category.products.add(product)
    return category


def category_page(client, start=None, **headers):
    params = {} if start is None else {"start": start}
    return client.get(reverse("lfs_category", kwargs={"slug": "fences"}), params, headers=headers)


def manufacturer_page(client, start=None, **headers):
    params = {} if start is None else {"start": start}
    return client.get(reverse("lfs_manufacturer", kwargs={"slug": "acme"}), params, headers=headers)


def listed(response) -> list[tuple[int, str]]:
    """The products of the list, in their order, each with the page it belongs to."""
    names = dict(Product.objects.values_list("id", "name"))
    cells = re.findall(r'data-list-page="(\d+)" data-product-id="(\d+)"', response.content.decode())
    return [(int(page), names[int(product)]) for page, product in cells]


def fences_on(*pages: int) -> list[tuple[int, str]]:
    """The fences of the given pages, two per page."""
    return [(page, f"Fence {i:02d}") for page in pages for i in (2 * page - 2, 2 * page - 1) if i < 13]


def next_link(response) -> str | None:
    """The address of the link that loads the next page, if any."""
    match = re.search(r'<a [^>]*data-load="next" rel="next"\s+href="([^"]*)"', response.content.decode())
    return match and match.group(1)


class TestCategory:
    def test_the_first_page_shows_its_products_the_count_and_a_link_to_the_next_page(self, client, fences):
        response = category_page(client)
        html = response.content.decode()

        assert listed(response) == fences_on(1)
        assert "You have seen 2 of 13 products" in html
        assert 'style="width: 15%"' in html
        assert next_link(response) == "/category-fences/?start=2"
        assert "To the start of the list" not in html

    def test_a_later_page_shows_the_pages_before_it_and_scrolls_to_it(self, client, fences):
        response = category_page(client, start=3)
        html = response.content.decode()

        assert listed(response) == fences_on(1, 2, 3)
        assert 'data-scroll-to-page="3"' in html
        assert "You have seen 6 of 13 products" in html
        assert next_link(response) == "/category-fences/?start=4"
        assert "To the start of the list" not in html

    def test_a_page_far_down_shows_five_pages_and_a_link_to_the_start(self, client, fences):
        response = category_page(client, start=6)

        assert listed(response) == fences_on(2, 3, 4, 5, 6)
        assert re.search(r'<a href="/category-fences/">\s*To the start of the list', response.content.decode())
        assert next_link(response) == "/category-fences/?start=7"

    def test_the_last_page_has_no_count_and_no_link(self, client, fences):
        response = category_page(client, start=7)
        html = response.content.decode()

        assert listed(response)[-1] == (7, "Fence 12")
        assert "data-load-more" not in html
        assert "You have seen" not in html
        assert next_link(response) is None

    def test_the_product_list_gets_the_products_of_that_page_only(self, client, fences):
        response = category_page(client, start=2, **LIST_HEADER)
        html = response.content.decode()

        assert listed(response) == fences_on(2)
        assert "<html" not in html
        assert "You have seen 4 of 13 products" in html
        assert next_link(response) == "/category-fences/?start=3"

    def test_both_answers_vary_by_the_header(self, client, fences):
        """Else a browser or proxy cache hands the bare list to a visitor who opens the page's address."""
        assert "X-LFS-Product-List" in category_page(client, start=2)["Vary"]
        assert "X-LFS-Product-List" in category_page(client, start=2, **LIST_HEADER)["Vary"]

    @pytest.mark.parametrize("start", ["abc", "0", "-1", "9999", ""])
    def test_an_invalid_page_shows_a_page_of_the_list(self, client, fences, start):
        response = category_page(client, start=start)

        assert response.status_code == 200
        assert listed(response)

    def test_another_sorting_starts_the_list_at_its_first_page(self, client, fences):
        response = client.post(
            reverse("lfs_catalog_set_sorting"),
            {"sorting": "-name"},
            HTTP_REFERER="/category-fences/?start=4&view=grid",
        )

        assert response["Location"] == "/category-fences/?view=grid"


class TestManufacturer:
    def test_a_later_page_shows_the_pages_before_it(self, client, fences):
        response = manufacturer_page(client, start=2)

        assert listed(response) == fences_on(1, 2)
        assert "data-follow-address" in response.content.decode()
        assert next_link(response) == "/manufacturer-acme/?start=3"

    def test_the_product_list_gets_the_products_of_that_page_only(self, client, fences):
        response = manufacturer_page(client, start=3, **LIST_HEADER)

        assert listed(response) == fences_on(3)
        assert "X-LFS-Product-List" in response["Vary"]

    @pytest.mark.parametrize("start", ["abc", "0", "-1", "9999"])
    def test_an_invalid_page_shows_a_page_of_the_list(self, client, fences, start):
        response = manufacturer_page(client, start=start)

        assert response.status_code == 200
        assert listed(response)


class TestSearch:
    @pytest.fixture
    def two_by_two(self, fences):
        """The shop shows two rows of two products per page; the search has no format of its own."""
        Shop.objects.update(product_rows=2, product_cols=2)

    def search(self, client, start=None):
        params = {"q": "fence"} if start is None else {"q": "fence", "start": start}
        return client.get(reverse("lfs_search"), params)

    def test_a_page_has_as_many_products_as_the_shops_rows_and_columns(self, client, two_by_two):
        response = self.search(client)

        assert [name for _, name in listed(response)] == [f"Fence {i:02d}" for i in range(4)]
        assert "You have seen 4 of 13 products" in response.content.decode()
        assert next_link(response) == "/search/?start=2&amp;q=fence"

    def test_a_later_page_shows_only_its_products_and_keeps_the_address(self, client, two_by_two):
        response = self.search(client, start=2)

        assert [name for _, name in listed(response)] == [f"Fence {i:02d}" for i in range(4, 8)]
        assert "data-follow-address" not in response.content.decode()

    def test_the_last_page_has_no_count_and_no_link(self, client, two_by_two):
        response = self.search(client, start=4)

        assert [name for _, name in listed(response)] == ["Fence 12"]
        assert "data-load-more" not in response.content.decode()


def list_total(response) -> str | None:
    """The number of products shown on the line of the list's heading, or None."""
    match = re.search(
        r'<div class="list-heading[^"]*">\s*<h1[^>]*>[^<]*</h1>\s*<span class="lfs-list-total">([^<]+)</span>',
        response.content.decode(),
    )
    return match and match.group(1)


def description_total(response) -> re.Match | None:
    """The number in the row of the category's description, after the text: group 1 is " hidden" when it is hidden,
    group 2 its text."""
    return re.search(
        r'<div class="list-intro">\s*<div class="description category-description">.*?</div>\s*'
        r'<span class="lfs-list-total"( hidden)?>([^<]+)</span>\s*</div>',
        response.content.decode(),
        re.S,
    )


class TestListTotal:
    def test_a_list_shows_its_number_of_products_also_when_it_fits_on_one_page(self, client, fences):
        """After filtering the list is often short; the visitor still wants to see how many products are left."""
        Category.objects.filter(slug="fences").update(product_rows=10)

        assert list_total(category_page(client)) == "13 products"

    def test_a_category_with_description_shows_its_number_beside_the_description(self, client, fences):
        """The number stands level with the description's last line, not beside the heading, and only once."""
        Category.objects.filter(slug="fences").update(description="<p>Fences of every height.</p>")

        response = category_page(client)

        match = description_total(response)
        assert match and not match.group(1) and match.group(2) == "13 products"
        assert list_total(response) is None
        assert response.content.decode().count('class="lfs-list-total"') == 1

    def test_a_category_with_only_empty_markup_as_description_shows_its_number_beside_the_heading(self, client, fences):
        """An editor leaves an empty paragraph behind; the number must not sit beside an empty row."""
        Category.objects.filter(slug="fences").update(description="<p> </p>")

        response = category_page(client)

        assert list_total(response) == "13 products"
        assert description_total(response) is None

    def test_a_category_with_description_filtered_to_nothing_keeps_its_number_hidden_beside_it(self, client, fences):
        """portlets.js finds the number beside the description too and shows it again when the filter finds products."""
        Category.objects.filter(slug="fences").update(description="<p>Fences of every height.</p>")
        category_page(client)
        client.post(reverse("lfs_set_price_filter", args=["fences"]), {"min": "1000", "max": "2000"})

        match = description_total(category_page(client))

        assert match and match.group(1) == " hidden"

    def test_a_list_without_products_shows_no_number(self, client, fences):
        Category.objects.create(name="Empty", slug="empty")

        assert list_total(client.get(reverse("lfs_category", kwargs={"slug": "empty"}))) is None

    def test_the_manufacturer_shows_its_number_of_products(self, client, fences):
        assert list_total(manufacturer_page(client)) == "13 products"

    @pytest.mark.parametrize(("query", "found"), [("fence", "13 products"), ("Fence 03", "1 product")])
    def test_the_search_shows_its_number_of_products_like_a_category(self, client, fences, query, found):
        """The search said it in a sentence; it shows the pill of the category lists instead."""
        response = client.get(reverse("lfs_search"), {"q": query})

        assert list_total(response) == found
        assert "You searched for" not in response.content.decode()

    def test_a_search_without_results_says_so(self, client, fences):
        response = client.get(reverse("lfs_search"), {"q": "xyz"})

        assert list_total(response) is None
        assert "No products were found." in response.content.decode()

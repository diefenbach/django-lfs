"""The helpers of lfs.core.utils that shop, management and add-ons use: reading numbers as typed, the default shop,
message cookies and JSON responses, redirects of renamed objects, the current categories and the category tree,
rows of objects, and the pagination."""

import json
from urllib.parse import unquote

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.redirects.models import Redirect
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.core.management import call_command
from django.core.paginator import Paginator
from django.test import RequestFactory
from django.utils.translation import gettext_lazy

from lfs.catalog.models import Category, Product
from lfs.core import utils
from lfs.core.models import Shop

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def shop():
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


@pytest.fixture
def request_():
    request = RequestFactory().get("/")
    request.user = AnonymousUser()
    request.session = SessionStore()
    return request


class TestAtof:
    @pytest.mark.parametrize(
        "value, expected", [("6,6", 6.6), ("6.6", 6.6), ("1234,5", 1234.5), ("1.234,56", 1234.56), (12, 12.0)]
    )
    def test_german_numbers_with_comma_or_point(self, settings, value, expected):
        settings.LANGUAGE_CODE = "de"

        assert utils.atof(value) == expected

    @pytest.mark.parametrize("value, expected", [("6.6", 6.6), ("1,234.56", 1234.56)])
    def test_english_numbers(self, settings, value, expected):
        settings.LANGUAGE_CODE = "en"

        assert utils.atof(value) == expected

    def test_no_number_raises_a_value_error(self, settings):
        settings.LANGUAGE_CODE = "de"

        with pytest.raises(ValueError):
            utils.atof("abc")


def test_the_default_shop_is_kept_on_the_request(request_, django_assert_num_queries):
    shop = utils.get_default_shop(request_)

    with django_assert_num_queries(0):
        assert utils.get_default_shop(request_) is shop
    assert shop == Shop.objects.get()


def test_import_symbol_returns_the_named_object():
    assert utils.import_symbol("lfs.core.models.Shop") is Shop

    with pytest.raises(AttributeError):
        utils.import_symbol("lfs.core.models.Missing")


class TestMessages:
    def test_set_message_cookie_redirects_with_the_quoted_message(self):
        response = utils.set_message_cookie("/cart/", "Größe gespeichert")

        assert response["Location"] == "/cart/"
        assert unquote(response.cookies["message"].value) == "Größe gespeichert"
        assert response.cookies["message"]["max-age"] == 2

    def test_a_message_redirect_without_message_sets_no_cookie(self):
        assert "message" not in utils.MessageHttpResponseRedirect("/cart/", "").cookies
        assert unquote(utils.MessageHttpResponseRedirect("/cart/", "Saved").cookies["message"].value) == "Saved"

    def test_the_ajax_response_holds_html_and_a_translated_message(self):
        response = utils.render_to_ajax_response([["#cart", "<p>1</p>"]], gettext_lazy("Saved"))

        assert response["Content-Type"] == "application/json"
        assert json.loads(response.content) == {"message": "Saved", "html": [["#cart", "<p>1</p>"]]}

    def test_is_ajax_looks_at_the_requested_with_header(self):
        assert utils.is_ajax(RequestFactory().get("/", HTTP_X_REQUESTED_WITH="XMLHttpRequest"))
        assert not utils.is_ajax(RequestFactory().get("/"))


class TestRedirects:
    def test_a_redirect_is_created_updated_and_removed(self, settings):
        utils.set_redirect_for("/product/old", "/product/new")
        utils.set_redirect_for("/product/old", "/product/newer")

        assert list(Redirect.objects.values_list("site_id", "old_path", "new_path")) == [
            (settings.SITE_ID, "/product/old", "/product/newer")
        ]
        assert utils.remove_redirect_for("/product/old") is True
        assert utils.remove_redirect_for("/product/old") is False
        assert not Redirect.objects.exists()


@pytest.fixture
def tree():
    """Clothes > Shirts > Polos, Shoes, and Hidden which is left out of the navigation."""
    clothes = Category.objects.create(name="Clothes", slug="clothes", level=1, position=1)
    shirts = Category.objects.create(name="Shirts", slug="shirts", parent=clothes, level=2)
    polos = Category.objects.create(name="Polos", slug="polos", parent=shirts, level=3)
    shoes = Category.objects.create(name="Shoes", slug="shoes", level=1, position=2)
    Category.objects.create(name="Hidden", slug="hidden", level=1, position=3, exclude_from_navigation=True)
    return clothes, shirts, polos, shoes


class TestCategories:
    def test_the_current_categories_of_a_category_are_it_and_its_parents(self, tree, request_):
        clothes, shirts, polos, _ = tree

        assert utils.get_current_categories(request_, polos) == [polos, shirts, clothes]

    def test_the_current_categories_of_a_product_follow_its_category(self, tree, request_):
        clothes, shirts, _, _ = tree
        shirt = Product.objects.create(name="Shirt", slug="shirt")
        shirts.products.add(shirt)

        assert utils.get_current_categories(request_, shirt) == [shirts, clothes]
        assert utils.get_current_categories(request_, None) == []

    def test_the_tree_expands_the_current_categories_only(self, tree):
        clothes, shirts, polos, shoes = tree
        Category.objects.create(name="Boots", slug="boots", parent=shoes, level=2)

        result = utils.CategoryTree(currents=[shirts, clothes], start_level=1, expand_level=0).get_category_tree()

        assert [(e["category"], e["is_current"]) for e in result] == [(clothes, True), (shoes, False)]
        assert [(e["category"], e["level"]) for e in result[0]["children"]] == [(shirts, 1)]
        assert result[0]["children"][0]["children"][0]["category"] == polos
        assert result[1]["children"] == []

    def test_the_tree_expands_everything_up_to_the_expand_level(self, tree):
        clothes, shirts, polos, _ = tree

        result = utils.CategoryTree(currents=[], start_level=1, expand_level=100).get_category_tree()

        assert result[0]["children"][0]["children"][0]["category"] == polos

    def test_a_tree_from_level_2_shows_only_the_children_of_the_current_category(self, tree):
        clothes, shirts, _, _ = tree
        Category.objects.create(name="Boots", slug="boots", parent=tree[3], level=2)

        result = utils.CategoryTree(currents=[clothes], start_level=2, expand_level=1).get_category_tree()

        assert [e["category"] for e in result] == [shirts]


@pytest.mark.parametrize(
    "count, per_row, expected", [(5, 2, [[0, 1], [2, 3], [4]]), (4, 2, [[0, 1], [2, 3]]), (0, 3, [])]
)
def test_get_lol_splits_objects_into_rows(count, per_row, expected):
    assert utils.getLOL(list(range(count)), per_row) == expected


class TestPagination:
    def pagination(self, page, total=20, path="/category-shirts/?start=8&sorting=name"):
        current = Paginator(list(range(total)), 1).page(page)
        return utils.lfs_pagination(RequestFactory().get(path), current, url="/category-shirts/")

    def test_a_window_of_pages_around_the_current_one_with_first_and_last(self):
        result = self.pagination(8)

        assert result["page_range"] == [5, 6, 7, 8, 9, 10, 11]
        assert (result["first_page"], result["last_page"]) == (1, 20)
        assert (result["prev"], result["next"], result["has_prev"], result["has_next"]) == (7, 9, True, True)

    def test_near_the_ends_the_window_moves_and_first_or_last_are_left_out(self):
        assert self.pagination(1, total=9)["page_range"] == [1, 2, 3, 4, 5, 6, 7]
        assert self.pagination(8, total=9)["page_range"] == [3, 4, 5, 6, 7, 8, 9]
        assert self.pagination(8, total=9)["last_page"] is None
        assert self.pagination(1, total=9)["first_page"] is None

    def test_other_query_parameters_are_kept_without_the_page(self):
        assert self.pagination(8)["getvars"] == "&sorting=name"

    def test_the_canonical_url_names_the_page_only_after_the_first(self):
        request = RequestFactory().get("/")

        assert utils.paginated_canonical_url(request, "/c/", self.pagination(1)) == "http://testserver/c/"
        assert utils.paginated_canonical_url(request, "/c/", self.pagination(3)) == "http://testserver/c/?start=3"

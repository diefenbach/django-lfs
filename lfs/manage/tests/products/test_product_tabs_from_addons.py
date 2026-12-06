"""Add-ons add their own tabs to the product management page through lfs.manage.products.tabs: they register the
tab's view, and django-lfs serves it under /manage/, so a shop does not have to include the add-on's URLs. The core
itself knows no add-on tabs (it used to ship the bulk prices tab, which failed without lfs_bulk_prices)."""

import importlib.util

import pytest
from django.contrib.auth import get_user_model
from django.http import HttpRequest, HttpResponse
from django.urls import reverse
from django.views.generic import TemplateView

from lfs.manage.products.tabs import ProductTab, register_product_tab, unregister_product_tab
from lfs.manage.products.views import ProductTabMixin


@pytest.fixture
def tab_template(tmp_path, settings):
    """A template for the add-on tab, found by Django's template loaders."""
    (tmp_path / "addon_tab.html").write_text("<p>Content of the add-on tab</p>")
    settings.TEMPLATES = [{**settings.TEMPLATES[0], "DIRS": [tmp_path, *settings.TEMPLATES[0].get("DIRS", [])]}]
    return "addon_tab.html"


class AddonTabView(ProductTabMixin, TemplateView):
    """What an add-on's tab view looks like; without a permission check of its own, which the core does."""

    tab_name = "addon"

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Answer with the product's id, to show that the view gets it."""
        return HttpResponse(f"Saved product {int(kwargs['id'])}")


@pytest.fixture
def addon_tab(tab_template):
    """Register an add-on tab, shown only for products whose SKU starts with "ADDON"."""
    tab = ProductTab(
        key="addon",
        label="Add-on tab",
        view=AddonTabView.as_view(),
        template=tab_template,
        show=lambda request, product: product.sku.startswith("ADDON"),
    )
    register_product_tab(tab)
    yield tab
    unregister_product_tab(tab.key)


def tab_url(product, key: str = "addon") -> str:
    return reverse("lfs_manage_product_tab", kwargs={"id": product.pk, "key": key})


def test_registered_tab_is_listed_for_matching_products(admin_client, product, addon_tab):
    product.sku = "ADDON-1"
    product.save()

    content = admin_client.get(reverse("lfs_manage_product_data", args=[product.pk])).content.decode()

    assert "Add-on tab" in content
    assert f'href="/manage/product/{product.pk}/tabs/addon/"' in content


def test_registered_tab_is_hidden_for_other_products(admin_client, product, addon_tab):
    content = admin_client.get(reverse("lfs_manage_product_data", args=[product.pk])).content.decode()

    assert "Add-on tab" not in content


def test_registered_tab_is_served_under_manage_without_urls_of_the_addon(admin_client, product, addon_tab):
    response = admin_client.get(f"/manage/product/{product.pk}/tabs/addon/")

    assert response.status_code == 200
    assert "Content of the add-on tab" in response.content.decode()


def test_the_tab_view_gets_the_product_id_and_handles_post(admin_client, product, addon_tab):
    response = admin_client.post(tab_url(product))

    assert response.content.decode() == f"Saved product {product.pk}"


def test_an_unknown_tab_is_not_found(admin_client, product, addon_tab):
    assert admin_client.get(tab_url(product, "unknown")).status_code == 404


def test_an_unregistered_tab_is_not_found(admin_client, product, addon_tab):
    unregister_product_tab("addon")

    assert admin_client.get(tab_url(product)).status_code == 404


def test_tab_of_an_unknown_product_is_not_found(admin_client, product, addon_tab):
    assert (
        admin_client.get(reverse("lfs_manage_product_tab", kwargs={"id": product.pk + 1, "key": "addon"})).status_code
        == 404
    )


def test_visitor_is_sent_to_the_login(client, product, addon_tab):
    response = client.get(tab_url(product))

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("lfs_login"))


@pytest.mark.parametrize("method", ["get", "post"])
def test_user_without_the_right_to_manage_the_shop_is_refused(client, product, addon_tab, method):
    client.force_login(get_user_model().objects.create_user("customer", "customer@example.com", "x"))

    response = getattr(client, method)(tab_url(product))

    assert response.status_code == 403
    assert "Saved product" not in response.content.decode()
    assert "Content of the add-on tab" not in response.content.decode()


def test_user_without_the_right_is_refused_also_for_an_unknown_tab(client, product):
    """The check comes first, so a visitor cannot find out which tabs exist."""
    client.force_login(get_user_model().objects.create_user("customer", "customer@example.com", "x"))

    assert client.get(tab_url(product, "unknown")).status_code == 403


@pytest.mark.skipif(
    importlib.util.find_spec("lfs_bulk_prices") is not None, reason="lfs_bulk_prices is installed and adds the tab"
)
def test_core_has_no_bulk_prices_tab_without_the_addon(admin_client, product):
    assert admin_client.get(tab_url(product, "bulk_prices")).status_code == 404


@pytest.fixture
def tab_with_url_name(tab_template):
    """Register a tab the old way: by the name of a URL the add-on provides (here the SEO tab's)."""
    with pytest.warns(DeprecationWarning):
        register_product_tab(
            ProductTab(key="old", label="Old add-on tab", url_name="lfs_manage_product_seo", template=tab_template)
        )
    yield
    unregister_product_tab("old")


def test_tab_registered_with_a_url_name_links_to_that_url(admin_client, product, tab_with_url_name):
    content = admin_client.get(reverse("lfs_manage_product_data", args=[product.pk])).content.decode()

    assert "Old add-on tab" in content
    assert f'href="{reverse("lfs_manage_product_seo", args=[product.pk])}"' in content


def test_tab_registered_with_a_url_name_is_not_served_by_the_generic_route(admin_client, product, tab_with_url_name):
    assert admin_client.get(tab_url(product, "old")).status_code == 404


def test_registering_a_tab_with_a_url_name_warns_that_it_goes_away(tab_template):
    tab = ProductTab(key="old", label="Old", url_name="lfs_manage_product_seo", template=tab_template)

    with pytest.warns(DeprecationWarning, match=r"django-lfs 2\.0.*view="):
        register_product_tab(tab)
    unregister_product_tab("old")


def test_registering_a_tab_with_a_view_does_not_warn(recwarn, tab_template):
    register_product_tab(ProductTab(key="new", label="New", view=AddonTabView.as_view(), template=tab_template))
    unregister_product_tab("new")

    assert not [warning for warning in recwarn if issubclass(warning.category, DeprecationWarning)]


@pytest.mark.parametrize(
    "target",
    [{}, {"view": AddonTabView.as_view(), "url_name": "lfs_manage_product_seo"}],
    ids=["neither", "both"],
)
def test_a_tab_needs_exactly_one_of_view_and_url_name(target):
    with pytest.raises(ValueError, match="exactly one"):
        ProductTab(key="tab", label="Tab", template="tab.html", **target)

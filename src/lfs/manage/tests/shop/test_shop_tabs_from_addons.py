"""Add-ons add their own tabs to the shop management page through lfs.manage.shop.tabs: they register the tab's view
and template, and django-lfs serves the view under /manage/shop/tabs/<key>/ inside the shop page, so a shop does not
have to include the add-on's URLs."""

import pytest
from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.http import HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.views.generic import FormView

from lfs.manage.shop.tabs import ShopTab, get_shop_tab, register_shop_tab, shop_tabs, unregister_shop_tab
from lfs.manage.shop.views import ShopTabMixin


class AddonForm(forms.Form):
    """A form with one required field, to show form errors on the tab."""

    container_id = forms.CharField()


class AddonTabView(ShopTabMixin, FormView):
    """What an add-on's tab view looks like; without a permission check of its own, which the core does."""

    tab_name = "addon"
    form_class = AddonForm

    def form_valid(self, form: AddonForm) -> HttpResponse:
        """Report what was saved and go back to the tab."""
        messages.success(self.request, f"Saved {form.cleaned_data['container_id']}")
        return HttpResponseRedirect(reverse("lfs_manage_shop_tab", kwargs={"key": self.tab_name}))


@pytest.fixture
def tab_template(tmp_path, settings):
    """A template for the add-on tab, found by Django's template loaders."""
    (tmp_path / "addon_tab.html").write_text("<p>Content of the add-on tab</p>{{ form.container_id.errors }}")
    settings.TEMPLATES = [{**settings.TEMPLATES[0], "DIRS": [tmp_path, *settings.TEMPLATES[0].get("DIRS", [])]}]
    return "addon_tab.html"


@pytest.fixture
def addon_tab(tab_template):
    """Register an add-on tab and remove it afterwards."""
    tab = ShopTab(key="addon", label="Add-on tab", view=AddonTabView.as_view(), template=tab_template)
    register_shop_tab(tab)
    yield tab
    unregister_shop_tab(tab.key)


@pytest.fixture
def manage_client(client, manage_user):
    client.force_login(manage_user)
    return client


def tab_url(key: str = "addon") -> str:
    return reverse("lfs_manage_shop_tab", kwargs={"key": key})


def tab_links(content: str) -> list[str]:
    """Return the hrefs of the shop page's tab navigation, in order."""
    nav = content.split('id="shopTabs"', 1)[1].split("</ul>", 1)[0]
    return [part.split('"', 1)[0] for part in nav.split('href="')[1:]]


@pytest.mark.django_db
def test_registered_tab_is_listed_with_its_label_after_the_builtin_tabs(manage_client, shop, addon_tab):
    content = manage_client.get(reverse("lfs_manage_shop_data")).content.decode()

    links = tab_links(content)
    assert links[0] == reverse("lfs_manage_shop_data")
    assert links[-1] == "/manage/shop/tabs/addon/"
    assert links.index(reverse("lfs_manage_shop_portlets")) < links.index("/manage/shop/tabs/addon/")
    assert "Add-on tab" in content


@pytest.mark.django_db
def test_builtin_tabs_keep_their_translated_labels(manage_client, shop, addon_tab, settings):
    settings.LANGUAGE_CODE = "de"

    content = manage_client.get(reverse("lfs_manage_shop_data")).content.decode()

    assert "Standardwerte" in content
    assert "Add-on tab" in content


@pytest.mark.django_db
def test_registered_tab_is_rendered_inside_the_shop_page_and_marked_active(manage_client, shop, addon_tab):
    response = manage_client.get(tab_url())

    content = response.content.decode()
    assert response.status_code == 200
    assert "Content of the add-on tab" in content
    assert 'id="shopTabsContent"' in content
    active = content.split('class="nav-link active"', 1)[1].split("</a>", 1)[0]
    assert 'href="/manage/shop/tabs/addon/"' in active
    assert "Add-on tab" in active


@pytest.mark.django_db
def test_builtin_tab_does_not_render_the_addon_template(manage_client, shop, addon_tab):
    content = manage_client.get(reverse("lfs_manage_shop_data")).content.decode()

    assert "Content of the add-on tab" not in content


@pytest.mark.django_db
def test_invalid_form_is_shown_again_on_the_tab_with_its_errors(manage_client, shop, addon_tab):
    response = manage_client.post(tab_url(), {"container_id": ""})

    content = response.content.decode()
    assert response.status_code == 200
    assert "Content of the add-on tab" in content
    assert "This field is required." in content


@pytest.mark.django_db
def test_valid_form_redirects_back_to_the_tab(manage_client, shop, addon_tab):
    response = manage_client.post(tab_url(), {"container_id": "GTM-1"}, follow=True)

    assert response.redirect_chain == [(tab_url(), 302)]
    assert "Saved GTM-1" in [str(message) for message in response.context["messages"]]
    assert "Content of the add-on tab" in response.content.decode()


@pytest.mark.django_db
def test_an_unknown_tab_is_not_found(manage_client, shop, addon_tab):
    assert manage_client.get(tab_url("unknown")).status_code == 404


@pytest.mark.django_db
def test_an_unregistered_tab_is_not_found_and_no_longer_listed(manage_client, shop, addon_tab):
    unregister_shop_tab("addon")

    assert manage_client.get(tab_url()).status_code == 404
    assert "/manage/shop/tabs/addon/" not in manage_client.get(reverse("lfs_manage_shop_data")).content.decode()


@pytest.mark.django_db
def test_visitor_is_sent_to_the_login(client, shop, addon_tab):
    response = client.get(tab_url())

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("lfs_login"))


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["get", "post"])
def test_user_without_the_right_to_manage_the_shop_is_refused(client, shop, addon_tab, method):
    client.force_login(get_user_model().objects.create_user("customer", "customer@example.com", "x"))

    response = getattr(client, method)(tab_url(), {"container_id": "GTM-1"})

    assert response.status_code == 403
    assert "Content of the add-on tab" not in response.content.decode()
    assert "Saved" not in response.content.decode()


@pytest.mark.django_db
def test_user_without_the_right_is_refused_also_for_an_unknown_tab(client, shop):
    """The check comes first, so a visitor cannot find out which tabs exist."""
    client.force_login(get_user_model().objects.create_user("customer", "customer@example.com", "x"))

    assert client.get(tab_url("unknown")).status_code == 403


def test_registering_the_same_key_again_replaces_the_tab(tab_template):
    first = ShopTab(key="addon", label="First", view=AddonTabView.as_view(), template=tab_template)
    second = ShopTab(key="addon", label="Second", view=AddonTabView.as_view(), template=tab_template)

    register_shop_tab(first)
    register_shop_tab(second)
    try:
        assert [tab for tab in shop_tabs() if tab.key == "addon"] == [second]
        assert get_shop_tab("addon") is second
    finally:
        unregister_shop_tab("addon")


def test_tabs_are_listed_in_registration_order(tab_template):
    view = AddonTabView.as_view()
    register_shop_tab(ShopTab(key="b", label="B", view=view, template=tab_template))
    register_shop_tab(ShopTab(key="a", label="A", view=view, template=tab_template))
    try:
        assert [tab.key for tab in shop_tabs()][-2:] == ["b", "a"]
    finally:
        unregister_shop_tab("a")
        unregister_shop_tab("b")


def test_get_shop_tab_without_a_key_returns_none():
    assert get_shop_tab(None) is None
    assert get_shop_tab("") is None

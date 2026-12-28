"""Header and footer: shop name, cart badge, and footer links from the shop's Footer actions."""

import re

import pytest
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.urls import reverse

from lfs.core.models import Action, ActionGroup, Shop
from lfs.theme.tests.test_product_images import png


@pytest.fixture
def shop(db):
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


def header_logo(client) -> str:
    """Return the source of the logo in the header, which links to the home page and is named after the shop."""
    html = client.get(reverse("lfs_shop_view")).content.decode()
    match = re.search(
        r'<a href="/" class="shop-brand"><img class="shop-logo(?: swinging-tag)?" src="([^"]*)" alt="LFS"></a>', html
    )
    assert match is not None
    return match.group(1)


def test_header_shows_the_logo_of_the_theme_when_the_shop_has_no_image(client, shop):
    assert header_logo(client) == "/static/lfs_theme/img/logo.svg"


def test_header_shows_the_image_of_the_shop(client, shop):
    shop_ = Shop.objects.get()
    shop_.image.save("logo.png", png(400, 100))
    assert header_logo(client) == Shop.objects.get().image.url


def test_cart_badge_is_hidden_while_the_cart_is_empty(client, shop):
    html = client.get(reverse("lfs_shop_view")).content.decode()
    assert re.search(r'<span id="cart-items-count" class="[^"]*\bcart-items-count\b[^"]*" hidden>', html)


def test_footer_links_come_from_the_footer_actions(client, shop):
    group, _ = ActionGroup.objects.get_or_create(name="Footer")
    Action.objects.create(group=group, title="Imprint", link="/page/imprint/", active=True, position=1)
    html = client.get(reverse("lfs_shop_view")).content.decode()
    assert '<a href="/page/imprint/">Imprint</a>' in html
    assert "/page/agb" not in html and "/page/datenschutz" not in html


def _account_menu(html: str) -> str:
    """Return the markup of the account menu behind the person icon."""
    start = html.index('<div class="dropdown account-menu">')
    return html[start : html.index("</ul>", start)]


def _assert_logout_form(menu: str) -> None:
    """The logout is a POST form with a CSRF token: the logout view refuses GET, so a plain link would fail."""
    form = re.search(rf'<form[^>]*action="{reverse("lfs_logout")}"[^>]*>.*?</form>', menu, re.S)
    assert form is not None
    assert 'method="post"' in form[0]
    assert 'name="csrfmiddlewaretoken"' in form[0]
    assert 'type="submit"' in form[0]


def test_account_menu_holds_my_account_manage_and_logout_for_a_superuser(admin_client, shop):
    html = admin_client.get(reverse("lfs_shop_view")).content.decode()

    menu = _account_menu(html)
    for name in ("lfs_my_account", "lfs_manage_dashboard"):
        assert f'href="{reverse(name)}"' in menu
    _assert_logout_form(menu)
    assert 'class="management"' not in html


def test_account_menu_holds_the_manage_link_for_a_shop_manager_who_is_no_superuser(client, django_user_model, shop):
    """A manager with only the permission to manage the shop (as in the public demo) may open the management, so the
    menu links to it; before, only superusers got the link."""
    manager = django_user_model.objects.create_user("manager", "manager@example.com", "secret")
    manager.user_permissions.add(Permission.objects.get(codename="manage_shop", content_type__app_label="core"))
    client.force_login(manager)

    menu = _account_menu(client.get(reverse("lfs_shop_view")).content.decode())

    assert f'href="{reverse("lfs_manage_dashboard")}"' in menu
    assert client.get(reverse("lfs_manage_dashboard")).status_code == 200


def test_account_menu_has_no_manage_link_for_a_customer(client, django_user_model, shop):
    client.force_login(django_user_model.objects.create_user("joe", "joe@example.com", "secret"))

    menu = _account_menu(client.get(reverse("lfs_shop_view")).content.decode())

    _assert_logout_form(menu)
    assert reverse("lfs_manage_dashboard") not in menu


def _header_band(html: str) -> str:
    """Return the markup of the band with the menu button and the search field."""
    start = html.index('<div class="header-band">')
    return html[start : html.index('<div class="header-actions">', start)]


def test_menu_button_and_search_field_share_the_band_below_the_logo(client, shop):
    """Below the desktop menu the band fills the space the menu leaves; the menu script binds the only button."""
    html = client.get(reverse("lfs_shop_view")).content.decode()

    band = _header_band(html)
    assert band.index('class="mobile-nav-toggle-btn"') < band.index('role="search"')
    assert "<span>Categories</span>" in band
    assert html.count('class="mobile-nav-toggle-btn"') == 1


def test_search_field_is_shown_on_small_screens_instead_of_a_search_icon(client, shop):
    html = client.get(reverse("lfs_shop_view")).content.decode()

    form = re.search(r'<form class="([^"]*)"[^>]*role="search"', _header_band(html)).group(1)
    assert "d-none" not in form.split()
    actions = html[html.index('<div class="header-actions">') :]
    assert "icon-search" not in actions[: actions.index('class="cart-link"')]


STAR = "https://github.com/diefenbach/django-lfs"
ISSUES = "https://github.com/diefenbach/django-lfs/issues"


def powered_by(client) -> str:
    """Return the line "Powered by LFS" of the footer."""
    html = client.get(reverse("lfs_shop_view")).content.decode()
    return re.search(r'<p class="powered-by[^"]*">(.*?)</p>', html, re.S).group(1)


def test_footer_has_no_github_links_by_default(client, shop):
    """A shop that runs LFS should not advertise its repository or send its customers there with bugs."""
    line = powered_by(client)

    assert 'href="https://django-lfs.com/"' in line
    assert "github.com" not in line


def test_footer_links_to_the_repository_with_lfs_show_github_star(client, shop, settings):
    settings.LFS_SHOW_GITHUB_STAR = True

    line = powered_by(client)

    assert re.search(rf'<a href="{STAR}">\s*<svg class="icon icon-star" .*?</svg>\s*Star on GitHub</a>', line)
    assert ISSUES not in line


def test_footer_links_to_the_issues_with_lfs_show_bug_report_link(client, shop, settings):
    settings.LFS_SHOW_BUG_REPORT_LINK = True

    line = powered_by(client)

    assert re.search(rf'Found a bug\?\s*<a href="{ISSUES}">Report it on GitHub</a>', line)
    assert f'href="{STAR}"' not in line

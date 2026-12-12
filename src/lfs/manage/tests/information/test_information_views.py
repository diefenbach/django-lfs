"""The environment page of the management shows the versions of LFS, Django, Python, the database and the apps."""

import html
import platform
import sqlite3
from importlib import metadata

import django
import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from lfs import __version__

pytestmark = pytest.mark.django_db

URL = reverse("lfs_manage_environment")


def group(content: str, title: str) -> str:
    """Returns the HTML of the app group with the given title on the environment page."""
    start = content.index(f'<h2 class="h6 card-title mb-0">{title}</h2>')
    return content[start : content.index("</section>", start)]


def support_text(content: str) -> str:
    """Returns the text the button "Copy for support" copies."""
    start = content.index(">", content.index('<textarea id="lfs-environment-text"')) + 1
    return html.unescape(content[start : content.index("</textarea>", start)])


def test_shows_the_versions_of_lfs_django_python_and_the_database(manager):
    content = manager.get(URL).content.decode()

    for version in (__version__, django.get_version(), platform.python_version(), f"SQLite {sqlite3.sqlite_version}"):
        assert f'<p class="h4 fw-bold mb-0">{version}</p>' in content


def test_shows_each_app_with_the_distribution_and_version_that_provide_it(manager):
    content = manager.get(URL).content.decode()

    extensions = group(content, "LFS extensions")
    assert "lfs_order_numbers" in extensions
    assert "lfs-order-numbers" in extensions
    assert metadata.version("lfs-order-numbers") in extensions
    others = group(content, "Other packages")
    assert "django_countries" in others
    assert metadata.version("django-countries") in others
    assert "lfs_order_numbers" not in others
    assert "N/A" not in content


def test_shows_an_app_without_distribution_as_in_project(manager, settings):
    settings.INSTALLED_APPS = [*settings.INSTALLED_APPS, "tests"]

    content = manager.get(URL).content.decode()

    in_project = group(content, "Apps in project")
    assert '<div class="fw-semibold">tests</div>' in in_project
    assert "in project" in in_project
    assert "tests" not in group(content, "Other packages")


def test_leaves_out_lfs_itself_and_djangos_own_apps(manager):
    content = manager.get(URL).content.decode()

    assert "lfs.voucher" not in content
    assert "django.contrib.auth" not in content


def test_lists_an_app_installed_by_its_app_config_path(manager, settings):
    """A project may list an app as ``"package.apps.SomeConfig"``; the page used to crash importing that path."""
    settings.INSTALLED_APPS = [
        "portlets.apps.PortletAppConfig" if app == "portlets" else app for app in settings.INSTALLED_APPS
    ]

    content = manager.get(URL).content.decode()

    assert f"portlets: django-portlets {metadata.version('django-portlets')}" in support_text(content)


def test_support_text_lists_the_versions_and_every_app_alphabetically(manager, settings):
    settings.INSTALLED_APPS = [*settings.INSTALLED_APPS, "tests"]

    lines = support_text(manager.get(URL).content.decode()).splitlines()

    assert lines[:5] == [
        f"LFS {__version__}",
        f"Django {django.get_version()}",
        f"Python {platform.python_version()}",
        f"SQLite {sqlite3.sqlite_version}",
        "",
    ]
    apps = lines[5:]
    assert f"lfs_order_numbers: lfs-order-numbers {metadata.version('lfs-order-numbers')}" in apps
    assert "tests: in project" in apps
    assert apps == sorted(apps)


def test_is_closed_to_users_who_may_not_manage_the_shop(client, shop):
    client.force_login(User.objects.create_user("customer", password="secret"))

    response = client.get(URL)

    assert response.status_code == 403
    assert __version__ not in response.content.decode()

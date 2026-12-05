"""The environment page of the management lists LFS's version and the other installed apps with theirs."""

import pytest
from django.urls import reverse

from lfs import __version__

pytestmark = pytest.mark.django_db


def test_lists_the_version_and_the_other_apps_by_name(client, admin_user, shop, settings):
    settings.INSTALLED_APPS = [*settings.INSTALLED_APPS]  # the page reads them as they are
    client.force_login(admin_user)

    context = client.get(reverse("lfs_manage_environment")).context
    names = [app["name"] for app in context["apps"]]

    assert context["lfs_version"] == __version__
    assert names == sorted(names)
    assert "lfs_contact" in names
    assert not [n for n in names if n == "lfs" or n.startswith(("lfs.", "django."))]
    assert {app["version"] for app in context["apps"] if app["name"] == "lfs_contact"} != {"N/A"}


def test_lists_an_app_installed_by_its_app_config_path(client, admin_user, shop, settings):
    """A project may list an app as ``"package.apps.SomeConfig"``; the page used to crash importing that path."""
    import portlets

    settings.INSTALLED_APPS = [
        "portlets.apps.PortletAppConfig" if app == "portlets" else app for app in settings.INSTALLED_APPS
    ]
    client.force_login(admin_user)

    response = client.get(reverse("lfs_manage_environment"))

    assert {"name": "portlets", "version": portlets.__version__} in response.context["apps"]
    assert portlets.__version__ in response.content.decode()

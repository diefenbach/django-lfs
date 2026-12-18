import platform
import sqlite3
from collections.abc import Mapping
from importlib import metadata
from typing import Any, TypedDict

import django
from django.apps import apps as app_registry
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db import connection
from django.utils.translation import pgettext
from django.views.generic.base import TemplateView

from lfs import __version__ as lfs_version


class AppInfo(TypedDict):
    """An installed app with the distribution that provides it."""

    name: str
    distribution: str | None
    version: str | None


def _database_info() -> str:
    """Returns the database vendor and server version, e.g. "PostgreSQL 17.4"; other vendors by name only."""
    if connection.vendor == "postgresql":
        connection.ensure_connection()
        major, minor = divmod(connection.pg_version, 10000)
        return f"PostgreSQL {major}.{minor}"
    if connection.vendor == "sqlite":
        return f"SQLite {sqlite3.sqlite_version}"
    return connection.display_name


def _distribution_for(package: str, distributions: Mapping[str, list[str]]) -> str | None:
    """Returns the name of the distribution that provides ``package``, or None if it lives in the project.

    Editable installs are missing from ``packages_distributions()``, so the package name itself is tried as a
    distribution name as well (``lfs_gtm`` finds ``lfs-gtm``).
    """
    if package in distributions:
        return distributions[package][0]
    try:
        return metadata.distribution(package).metadata["Name"]
    except metadata.PackageNotFoundError:
        return None


def _app_infos() -> list[AppInfo]:
    """Returns the installed apps (without LFS core and Django contrib) with their distribution and version."""
    distributions = metadata.packages_distributions()
    infos: list[AppInfo] = []
    for app_config in app_registry.get_app_configs():
        name = app_config.name
        if name == "lfs" or name.startswith(("lfs.", "django.")):
            continue
        top_level = name.split(".")[0]
        distribution = _distribution_for(top_level, distributions)
        if distribution:
            infos.append({"name": name, "distribution": distribution, "version": metadata.version(distribution)})
        else:
            infos.append(
                {"name": name, "distribution": None, "version": getattr(app_config.module, "__version__", None)}
            )
    return infos


class EnvironmentView(PermissionRequiredMixin, TemplateView):
    """Displays the versions of LFS, Django, Python, the database and the installed apps."""

    template_name = "manage/information/environment.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Adds the core versions, the installed apps in groups and a plain-text summary for support requests."""
        context = super().get_context_data(**kwargs)

        apps = sorted(_app_infos(), key=lambda a: a["name"])
        extensions = [a for a in apps if a["distribution"] and a["name"].startswith("lfs_")]
        project_apps = [a for a in apps if not a["distribution"]]
        other_apps = [a for a in apps if a["distribution"] and not a["name"].startswith("lfs_")]

        django_version = django.get_version()
        python_version = platform.python_version()
        database = _database_info()

        lines = [
            f"LFS {lfs_version}",
            f"Django {django_version}",
            f"Python {python_version}",
            database,
            "",
        ]
        for app in apps:
            if app["distribution"]:
                lines.append(f"{app['name']}: {app['distribution']} {app['version']}")
            else:
                lines.append(
                    f"{app['name']}: {pgettext('manage', 'in project')}{' ' + app['version'] if app['version'] else ''}"
                )

        context.update(
            {
                "lfs_version": lfs_version,
                "django_version": django_version,
                "python_version": python_version,
                "database": database,
                "groups": [
                    {"title": pgettext("manage", "LFS extensions"), "apps": extensions},
                    {"title": pgettext("manage", "Apps in project"), "apps": project_apps},
                    {"title": pgettext("manage", "Other packages"), "apps": other_apps},
                ],
                "support_text": "\n".join(lines),
            }
        )

        return context

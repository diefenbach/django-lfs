from typing import Any

from django.apps import apps as app_registry
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.views.generic.base import TemplateView

from lfs import __version__ as lfs_version


class EnvironmentView(PermissionRequiredMixin, TemplateView):
    """Displays miscellaneous information about the environment."""

    template_name = "manage/information/environment.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Adds LFS's version and the installed non-LFS, non-Django apps with their ``__version__`` ("N/A" if none).

        The apps come from the app registry, so an app listed by its ``AppConfig`` path appears under its package name.
        """
        context = super().get_context_data(**kwargs)

        apps = []
        for app_config in app_registry.get_app_configs():
            name = app_config.name
            if name == "lfs" or name.startswith(("lfs.", "django.")):
                continue
            apps.append({"name": name, "version": getattr(app_config.module, "__version__", "N/A")})

        apps.sort(key=lambda k: k["name"])

        context.update(
            {
                "lfs_version": lfs_version,
                "apps": apps,
            }
        )

        return context

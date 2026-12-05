"""The app config of the theme."""

from django.apps import AppConfig


class ThemeConfig(AppConfig):
    """Keeps the label of the former package lfs-theme, so a project that still lists ``lfs_theme`` next to
    ``LFS_APPS`` fails at startup with Django's error about a duplicate label instead of mixing two themes."""

    name = "lfs.theme"
    label = "lfs_theme"

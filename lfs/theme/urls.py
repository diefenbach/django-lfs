"""URLs of the theme, included by lfs.core.urls."""

from django.urls import path

from lfs.theme import views

urlpatterns = [
    path("theme/mobile-menu/", views.mobile_menu, name="lfs_theme_mobile_menu"),
]

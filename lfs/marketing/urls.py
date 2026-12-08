"""Shop URLs of the marketing app."""

from django.urls import re_path

from . import views

urlpatterns = [
    re_path(r"^topseller/$", views.topseller_view, name="lfs_topseller"),
]

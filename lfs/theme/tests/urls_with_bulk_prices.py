"""URLs for tests with the lfs_bulk_prices add-on installed: the theme's test URLs plus the add-on's."""

from django.urls import include, path

from lfs_theme.tests.urls import urlpatterns as theme_urlpatterns

urlpatterns = [path("bulk-prices/", include("lfs_bulk_prices.urls")), *theme_urlpatterns]

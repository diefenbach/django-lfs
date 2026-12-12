"""URLs for tests with the lfs_bulk_prices add-on installed: the test URLs of django-lfs plus the add-on's."""

from django.urls import include, path

from tests.urls import urlpatterns as lfs_urlpatterns

urlpatterns = [path("bulk-prices/", include("lfs_bulk_prices.urls")), *lfs_urlpatterns]

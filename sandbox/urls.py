"""URLs of the sandbox: the shop, the management interface, the reviews, Django's admin, and the uploaded files.

An add-on with URLs of its own (e.g. lfs_carousel, lfs_paypal) needs its include added here for now, as in a shop's
project; see "Developing LFS" in the docs.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("", include("lfs.core.urls")),
    path("manage/", include("lfs.manage.urls")),
    path("reviews/", include("reviews.urls")),
    path("admin/", admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

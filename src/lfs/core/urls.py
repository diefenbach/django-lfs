from django.urls import include, re_path
from django.contrib.auth import views as auth_views
from django.contrib.sitemaps import views as sitemap_views

from . import views
from .sitemaps import configured_sitemaps

urlpatterns = [
    # Auth
    re_path(r"^password-reset/$", auth_views.PasswordResetView.as_view(), name="lfs_password_reset"),
    re_path(r"^password-reset-done/$", auth_views.PasswordResetDoneView.as_view(), name="password_reset_done"),
    re_path(
        r"^password-reset-confirm/(?P<uidb64>[-\w]*)/(?P<token>[-\w]*)/$",
        auth_views.PasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    re_path(
        r"^password-reset-complete/$", auth_views.PasswordResetCompleteView.as_view(), name="password_reset_complete"
    ),
    # LFS modules
    re_path(r"", include("lfs.cart.urls")),
    re_path(r"", include("lfs.catalog.urls")),
    re_path(r"", include("lfs.checkout.urls")),
    re_path(r"", include("lfs.customer.urls")),
    re_path(r"", include("lfs.manufacturer.urls")),
    re_path(r"", include("lfs.marketing.urls")),
    re_path(r"", include("lfs.page.urls")),
    re_path(r"", include("lfs.search.urls")),
    # Contact
    re_path(r"", include("lfs.contact.urls")),
    # Theme
    re_path(r"", include("lfs.theme.urls")),
    # Shop
    re_path(r"^$", views.shop_view, name="lfs_shop_view"),
    # Robots
    re_path(r"^robots.txt$", views.TextTemplateView.as_view(template_name="lfs/shop/robots.txt")),
]

# Sitemap urls. The URL configuration is built once, so the sitemap classes of LFS_SITEMAPS are read at import time.
urlpatterns += [
    re_path(
        r"^sitemap.xml$",
        sitemap_views.sitemap,
        {"sitemaps": configured_sitemaps()},
    ),
]

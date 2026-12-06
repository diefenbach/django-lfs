from django.urls import path
from django.views.generic import RedirectView

from . import views

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="lfs_manage_dashboard"), name="lfs_manage"),
    path("dashboard/", views.dashboard, name="lfs_manage_dashboard"),
    path("dashboard/customize/", views.customize, name="lfs_manage_dashboard_customize"),
    path("dashboard/move/", views.move, name="lfs_manage_dashboard_move"),
    path("dashboard/resize/", views.resize, name="lfs_manage_dashboard_resize"),
    path("dashboard/low-stock/", views.low_stock, name="lfs_manage_dashboard_low_stock"),
    path("dashboard/reset/", views.reset, name="lfs_manage_dashboard_reset"),
]

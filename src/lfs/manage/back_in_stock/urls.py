from django.urls import path

from lfs.manage.back_in_stock import views

urlpatterns = [
    path("back-in-stock/", views.BackInStockListView.as_view(), name="lfs_manage_back_in_stock"),
    path(
        "back-in-stock/filter/",
        views.ApplyBackInStockFiltersView.as_view(),
        name="lfs_manage_apply_back_in_stock_filters",
    ),
    path(
        "back-in-stock/filter/reset/",
        views.ResetBackInStockFiltersView.as_view(),
        name="lfs_manage_reset_back_in_stock_filters",
    ),
    path(
        "back-in-stock/<int:pk>/delete-confirm/",
        views.BackInStockDeleteConfirmView.as_view(),
        name="lfs_manage_delete_back_in_stock_confirm",
    ),
    path(
        "back-in-stock/<int:pk>/delete/",
        views.BackInStockDeleteView.as_view(),
        name="lfs_manage_delete_back_in_stock",
    ),
    path(
        "back-in-stock/set-ordering/<str:ordering>/",
        views.SetBackInStockOrderingView.as_view(),
        name="lfs_manage_set_back_in_stock_ordering",
    ),
]

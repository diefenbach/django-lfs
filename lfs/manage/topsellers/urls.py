from django.urls import path
from lfs.manage.topsellers import views as topseller_views

urlpatterns = [
    path(
        "topsellers",
        topseller_views.ManageTopsellerView.as_view(),
        name="lfs_manage_topseller",
    ),
    path(
        "topsellers/save",
        topseller_views.SaveTopsellerView.as_view(),
        name="lfs_manage_save_topseller",
    ),
]

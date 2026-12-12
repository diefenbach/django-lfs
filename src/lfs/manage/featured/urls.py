from django.urls import path
from lfs.manage.featured import views as featured_views

urlpatterns = [
    path(
        "featured",
        featured_views.ManageFeaturedView.as_view(),
        name="lfs_manage_featured",
    ),
    path(
        "featured/save",
        featured_views.SaveFeaturedView.as_view(),
        name="lfs_manage_save_featured",
    ),
]

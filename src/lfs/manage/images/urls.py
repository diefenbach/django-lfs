from django.urls import path

from .views import (
    ImagesListView,
    ImagePreviewView,
    DeleteImagesConfirmView,
    DeleteImagesView,
    AddImagesView,
)

urlpatterns = [
    path("images/", ImagesListView.as_view(), name="lfs_manage_images_list"),
    path("images/preview/<int:image_id>/", ImagePreviewView.as_view(), name="lfs_manage_images_preview"),
    path("images/delete/confirm/", DeleteImagesConfirmView.as_view(), name="lfs_manage_images_delete_confirm"),
    path("images/add/", AddImagesView.as_view(), name="lfs_manage_images_add"),
    path("images/delete/", DeleteImagesView.as_view(), name="lfs_manage_images_delete"),
]

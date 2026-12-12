from django.urls import path
from lfs.manage.portlets import views as lfs_portlets

urlpatterns = [
    path(
        "portlets/add/<int:object_type_id>/<int:object_id>",
        lfs_portlets.AddPortletView.as_view(),
        name="lfs_add_portlet",
    ),
    path(
        "portlets/save/<int:object_type_id>/<int:object_id>",
        lfs_portlets.SavePortletsView.as_view(),
        name="lfs_save_portlets",
    ),
    path(
        "portlets/remove-confirm/<int:object_type_id>/<int:object_id>",
        lfs_portlets.RemovePortletsConfirmView.as_view(),
        name="lfs_remove_portlets_confirm",
    ),
    path(
        "portlets/edit/<int:portletassignment_id>",
        lfs_portlets.EditPortletView.as_view(),
        name="lfs_edit_portlet",
    ),
]

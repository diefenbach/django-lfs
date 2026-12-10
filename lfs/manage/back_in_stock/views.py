"""The back-in-stock notifications in the management: the list of the customers' subscriptions and deleting one."""

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import DeleteView, TemplateView

from lfs.catalog.models import BackInStockSubscription
from lfs.manage.load_on_scroll import LoadOnScrollMixin, get_page
from lfs.manage.mixins import DirectDeleteMixin


class BackInStockListView(PermissionRequiredMixin, LoadOnScrollMixin, TemplateView):
    """All subscriptions, newest first, with product, e-mail address, creation and confirmation; the rows load on
    scroll."""

    permission_required = "core.manage_shop"
    template_name = "manage/back_in_stock/back_in_stock_list.html"
    rows_template_name = "manage/back_in_stock/_back_in_stock_rows.html"

    def get_context_data(self, **kwargs: object) -> dict[str, object]:
        """Adds the requested page of subscriptions as ``page``."""
        context = super().get_context_data(**kwargs)
        subscriptions = BackInStockSubscription.objects.select_related("product", "product__parent")
        context["page"] = get_page(self.request, subscriptions, 50)
        return context


class BackInStockDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """The content of the modal that asks before a subscription is deleted."""

    permission_required = "core.manage_shop"
    template_name = "manage/back_in_stock/delete_back_in_stock.html"

    def get_context_data(self, **kwargs: object) -> dict[str, object]:
        """Adds the subscription as ``subscription``; 404 for an unknown one."""
        context = super().get_context_data(**kwargs)
        context["subscription"] = get_object_or_404(BackInStockSubscription, pk=self.kwargs["pk"])
        return context


class BackInStockDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes a subscription (POST from the confirmation modal only) and shows the list again."""

    model = BackInStockSubscription
    permission_required = "core.manage_shop"
    success_message = _("The notification has been deleted.")

    def get_success_url(self) -> str:
        """The list of subscriptions."""
        return reverse("lfs_manage_back_in_stock")

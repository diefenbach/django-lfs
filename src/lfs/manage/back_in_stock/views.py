"""The back-in-stock notifications in the management: the list of the customers' subscriptions and deleting one."""

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import Q, QuerySet
from django.http import HttpRequest, HttpResponse
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views.generic import DeleteView, TemplateView, View

from lfs.catalog.models import BackInStockSubscription
from lfs.core.utils import get_default_shop
from lfs.manage.back_in_stock.forms import BackInStockFilterForm
from lfs.manage.list_ordering import ListOrdering, SetListOrderingView
from lfs.manage.load_on_scroll import LIST_PAGE_SIZE, LoadOnScrollMixin, get_page
from lfs.manage.mixins import DirectDeleteMixin


# The session key of the list's filter.
FILTERS_SESSION_KEY = "back-in-stock-filters"

# The columns the list can be ordered by; the newest subscription comes first.
BACK_IN_STOCK_ORDERING = ListOrdering(
    "back-in-stock",
    {
        "product": "product__name",
        "email": "email",
        "created": "created",
        "confirmed": "confirmed",
        "notified": "notified",
    },
    default="created",
)


def filter_subscriptions(
    subscriptions: QuerySet[BackInStockSubscription], filters: dict[str, str]
) -> QuerySet[BackInStockSubscription]:
    """The subscriptions whose product name or e-mail address contains ``filters["search"]`` and which are in the
    state ``filters["status"]`` (waiting: confirmed, not notified; unconfirmed; notified)."""
    if search := filters.get("search"):
        subscriptions = subscriptions.filter(
            Q(email__icontains=search) | Q(product__name__icontains=search) | Q(product__parent__name__icontains=search)
        )
    status = filters.get("status")
    if status == "waiting":
        subscriptions = subscriptions.filter(confirmed__isnull=False, notified__isnull=True)
    elif status == "unconfirmed":
        subscriptions = subscriptions.filter(confirmed__isnull=True)
    elif status == "notified":
        subscriptions = subscriptions.filter(notified__isnull=False)
    return subscriptions


class BackInStockListView(PermissionRequiredMixin, LoadOnScrollMixin, TemplateView):
    """All subscriptions, newest first, with product, e-mail address, creation and confirmation; the rows load on
    scroll."""

    permission_required = "core.manage_shop"
    template_name = "manage/back_in_stock/back_in_stock_list.html"
    rows_template_name = "manage/back_in_stock/_back_in_stock_rows.html"

    def get_context_data(self, **kwargs: object) -> dict[str, object]:
        """Adds the requested page of subscriptions as ``page``, in the chosen order (``ordering``,
        ``ordering_order``)."""
        context = super().get_context_data(**kwargs)
        filters = self.request.session.get(FILTERS_SESSION_KEY, {})
        subscriptions = BackInStockSubscription.objects.select_related("product", "product__parent")
        subscriptions = BACK_IN_STOCK_ORDERING.apply(filter_subscriptions(subscriptions, filters), self.request.session)
        context["page"] = get_page(self.request, subscriptions, LIST_PAGE_SIZE)
        context.update(BACK_IN_STOCK_ORDERING.context(self.request.session))
        context["filter_form"] = BackInStockFilterForm(initial=filters)
        context["filtered"] = bool(filters)
        context["notifications_on"] = get_default_shop(self.request).back_in_stock_notifications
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
    success_message = pgettext_lazy("manage", "The notification has been deleted.")

    def get_success_url(self) -> str:
        """The list of subscriptions."""
        return reverse("lfs_manage_back_in_stock")


class ApplyBackInStockFiltersView(PermissionRequiredMixin, View):
    """Stores the posted filter of the list in the session and shows the list again."""

    permission_required = "core.manage_shop"
    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        """Keeps the non-empty fields of a valid filter form."""
        form = BackInStockFilterForm(request.POST)
        if form.is_valid():
            request.session[FILTERS_SESSION_KEY] = {k: v for k, v in form.cleaned_data.items() if v}
        return redirect("lfs_manage_back_in_stock")


class ResetBackInStockFiltersView(PermissionRequiredMixin, View):
    """Removes the list's filter and shows the list again."""

    permission_required = "core.manage_shop"

    def get(self, request: HttpRequest) -> HttpResponse:
        """Drops the filter from the session."""
        request.session.pop(FILTERS_SESSION_KEY, None)
        return redirect("lfs_manage_back_in_stock")


class SetBackInStockOrderingView(SetListOrderingView):
    """Orders the back-in-stock list by a column."""

    list_ordering = BACK_IN_STOCK_ORDERING
    list_url_name = "lfs_manage_back_in_stock"

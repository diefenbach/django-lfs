from typing import Dict, List, Tuple, Any, Optional

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count, Q, QuerySet
from django.forms import Form
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views.generic import UpdateView, FormView, CreateView, DeleteView, RedirectView, TemplateView, View

import lfs.core.utils
import lfs.voucher.utils
from lfs.manage.mixins import DirectDeleteMixin, HtmxRedirectMixin
from lfs.tax.models import Tax
from lfs.voucher.models import Voucher, active_reservations_since
from lfs.voucher.models import VoucherGroup
from lfs.voucher.models import VoucherOptions
from lfs.manage.vouchers.forms import VoucherForm
from lfs.manage.vouchers.forms import VoucherGroupAddForm
from lfs.manage.vouchers.forms import VoucherOptionsForm


class ManageVoucherGroupsView(PermissionRequiredMixin, RedirectView):
    """Dispatches to the first voucher group or to the add voucher group form."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        try:
            vg = VoucherGroup.objects.all().order_by("name")[0]
            return reverse("lfs_manage_voucher_group", kwargs={"id": vg.id})
        except IndexError:
            return reverse("lfs_manage_no_voucher_groups")


class NoVoucherGroupsView(PermissionRequiredMixin, TemplateView):
    """Displays that no voucher groups exist."""

    permission_required = "core.manage_shop"
    template_name = "manage/voucher/no_voucher_groups.html"


class VoucherGroupTabMixin:
    """Mixin for tab navigation in VoucherGroup views."""

    template_name = "manage/voucher/voucher_group.html"
    tab_name: Optional[str] = None

    def get_voucher_group(self) -> VoucherGroup:
        """Gets the VoucherGroup object."""
        return get_object_or_404(VoucherGroup, pk=self.kwargs["id"])

    def get_voucher_groups_queryset(self):
        """Returns filtered VoucherGroups based on search parameter."""
        queryset = VoucherGroup.objects.all().order_by("name")
        search_query = self.request.GET.get("q", "").strip()

        if search_query:
            queryset = queryset.filter(name__icontains=search_query)

        return queryset

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with tab navigation and VoucherGroup."""
        ctx = super().get_context_data(**kwargs)
        voucher_group = getattr(self, "object", None) or self.get_voucher_group()

        ctx.update(
            {
                "voucher_group": voucher_group,
                "voucher_groups": self.get_voucher_groups_queryset(),
                "search_query": self.request.GET.get("q", ""),
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(voucher_group),
            }
        )
        return ctx

    def _get_tabs(self, voucher_group: VoucherGroup) -> List[Tuple[str, str]]:
        """Creates tab navigation URLs with search parameter."""
        search_query = self.request.GET.get("q", "").strip()

        data_url = reverse("lfs_manage_voucher_group", args=[voucher_group.pk])
        vouchers_url = reverse("lfs_manage_voucher_group_vouchers", args=[voucher_group.pk])
        options_url = reverse("lfs_manage_voucher_group_options", args=[voucher_group.pk])

        # Add search parameter if present
        if search_query:
            from urllib.parse import urlencode

            query_params = urlencode({"q": search_query})
            data_url += "?" + query_params
            vouchers_url += "?" + query_params
            options_url += "?" + query_params

        return [
            ("data", data_url),
            ("vouchers", vouchers_url),
            ("options", options_url),
        ]


class VoucherGroupDataView(PermissionRequiredMixin, VoucherGroupTabMixin, UpdateView):
    """View for data tab of a VoucherGroup."""

    model = VoucherGroup
    form_class = VoucherGroupAddForm
    tab_name = "data"
    help_anchor = "vouchers-management-data"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the data tab after successful save."""
        return reverse("lfs_manage_voucher_group", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "Voucher group has been saved."))
        return response


class VoucherGroupVouchersView(PermissionRequiredMixin, VoucherGroupTabMixin, FormView):
    """View for vouchers tab of a VoucherGroup."""

    tab_name = "vouchers"
    help_anchor = "vouchers-management-vouchers"
    template_name = "manage/voucher/voucher_group.html"
    permission_required = "core.manage_shop"
    form_class = VoucherForm

    def get_voucher_group(self) -> VoucherGroup:
        """Overrides to use id from kwargs."""
        return get_object_or_404(VoucherGroup, pk=self.kwargs["id"])

    def get_success_url(self) -> str:
        """Stays on the vouchers tab."""
        return reverse("lfs_manage_voucher_group_vouchers", kwargs={"id": self.kwargs["id"]})

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Handles adding vouchers; deleting them goes through ``VouchersDeleteView`` after a confirmation."""
        if "add_vouchers" in request.POST:
            return self._handle_add_vouchers(request)

        return super().post(request, *args, **kwargs)

    def _handle_add_vouchers(self, request: HttpRequest) -> HttpResponse:
        """Handles adding vouchers."""
        voucher_group = self.get_voucher_group()
        form = VoucherForm(data=request.POST)

        if form.is_valid():
            # The cleaned data, not the raw POST: dates come in the manager's format, e.g. 04.12.2026.
            data = form.cleaned_data
            created_count = 0
            for i in range(data["amount"]):
                number = lfs.voucher.utils.create_voucher_number()
                counter = 0
                while Voucher.objects.filter(number=number).exists() and counter < 100:
                    number = lfs.voucher.utils.create_voucher_number()
                    counter += 1

                if counter == 100:
                    messages.error(
                        self.request,
                        pgettext_lazy("manage", "Unable to create unique vouchers for the options specified."),
                    )
                    break

                Voucher.objects.create(
                    number=number,
                    group=voucher_group,
                    creator=request.user,
                    kind_of=data["kind_of"],
                    value=data["value"],
                    start_date=data["start_date"],
                    end_date=data["end_date"],
                    effective_from=data["effective_from"],
                    tax_id=data["tax"] or None,
                    limit=data["limit"],
                    sums_up=data["sums_up"],
                )
                created_count += 1

            if created_count > 0:
                messages.success(self.request, pgettext_lazy("manage", "Vouchers have been created."))

        return HttpResponseRedirect(self.get_success_url())

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with vouchers and taxes. Each voucher gets the number of its active reservations
        (``reserved``) and its ``status``."""
        ctx = super().get_context_data(**kwargs)
        voucher_group = self.get_voucher_group()

        # Filter vouchers based on search and usage status
        vouchers = voucher_group.vouchers.all()

        # Search filter
        search_query = self.request.GET.get("voucher_search", "").strip()
        if search_query:
            vouchers = vouchers.filter(number__icontains=search_query)

        # Usage status filter
        usage_filter = self.request.GET.get("usage_filter", "").strip()
        if usage_filter == "used":
            vouchers = vouchers.filter(used_amount__gt=0)
        elif usage_filter == "unused":
            vouchers = vouchers.filter(used_amount__isnull=True) | vouchers.filter(used_amount=0)

        # The active reservations of all vouchers in one query, for each voucher's status and uses.
        vouchers = list(
            vouchers.annotate(
                reserved=Count("reservations", filter=Q(reservations__created__gt=active_reservations_since()))
            )
        )
        for voucher in vouchers:
            voucher.status = voucher.get_status(voucher.reserved)

        ctx.update(
            {
                "voucher_group": voucher_group,
                "vouchers": vouchers,
                "taxes": Tax.objects.all(),
                "voucher_search": search_query,
                "usage_filter": usage_filter,
            }
        )
        return ctx


class VoucherGroupOptionsView(PermissionRequiredMixin, VoucherGroupTabMixin, UpdateView):
    """View for options tab - global voucher options."""

    model = VoucherOptions
    form_class = VoucherOptionsForm
    tab_name = "options"
    help_anchor = "vouchers-management-options"
    permission_required = "core.manage_shop"

    def get_object(self, queryset=None):
        """Gets or creates the global VoucherOptions object."""
        try:
            return VoucherOptions.objects.all()[0]
        except IndexError:
            return VoucherOptions.objects.create()

    def get_success_url(self) -> str:
        """Stays on the options tab."""
        return reverse("lfs_manage_voucher_group_options", kwargs={"id": self.kwargs["id"]})

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "Voucher options have been saved."))
        return response

    def get_context_data(self, **kwargs):
        """Override to ensure correct voucher_group context."""
        ctx = super().get_context_data(**kwargs)
        # Make sure we get the correct voucher group from URL, not from the VoucherOptions object
        voucher_group = get_object_or_404(VoucherGroup, pk=self.kwargs["id"])
        ctx.update(
            {
                "voucher_group": voucher_group,
                "voucher_groups": self.get_voucher_groups_queryset(),
                "search_query": self.request.GET.get("q", ""),
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(voucher_group),
            }
        )
        return ctx


class VoucherGroupCreateView(HtmxRedirectMixin, PermissionRequiredMixin, CreateView):
    """Provides a modal form to add a new voucher group."""

    model = VoucherGroup
    form_class = VoucherGroupAddForm
    template_name = "manage/voucher/add_voucher_group.html"
    permission_required = "core.manage_shop"

    def form_valid(self, form):
        """Saves voucher group with creator and redirects."""
        voucher_group = form.save(commit=False)
        voucher_group.creator = self.request.user
        voucher_group.save()

        messages.success(self.request, pgettext_lazy("manage", "Voucher group has been added."))
        return HttpResponseRedirect(reverse("lfs_manage_voucher_group", kwargs={"id": voucher_group.id}))

    def get_success_url(self):
        """Return the URL to redirect to after successful form submission."""
        return reverse("lfs_manage_voucher_group", kwargs={"id": self.object.id})


def selected_vouchers(voucher_group: VoucherGroup, voucher_ids: List[str]) -> QuerySet[Voucher]:
    """Return the vouchers of ``voucher_group`` among the posted ``voucher_ids``; ids that are not numbers or belong
    to another group are left out."""
    return voucher_group.vouchers.filter(pk__in=[i for i in voucher_ids if i.isdigit()])


class VouchersDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal to confirm deleting the vouchers selected on the vouchers tab of a voucher group.

    Reads the selected ids from ``voucher-ids`` (GET) and shows how many of them will be deleted and how many of
    those were already used. Deletes nothing; its form posts to ``VouchersDeleteView``.
    """

    template_name = "manage/voucher/delete_vouchers.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        context = super().get_context_data(**kwargs)
        voucher_group = get_object_or_404(VoucherGroup, pk=self.kwargs["id"])
        vouchers = selected_vouchers(voucher_group, self.request.GET.getlist("voucher-ids"))
        context.update(
            {
                "voucher_group": voucher_group,
                "voucher_ids": list(vouchers.values_list("pk", flat=True)),
                "used_count": vouchers.filter(used_amount__gt=0).count(),
            }
        )
        return context


class VouchersDeleteView(PermissionRequiredMixin, View):
    """Deletes the vouchers confirmed in the modal of ``VouchersDeleteConfirmView`` and returns to the vouchers tab.

    Only POST; ids of other groups and malformed ids are ignored.
    """

    permission_required = "core.manage_shop"
    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Delete the posted ``voucher-ids`` of the group and tell the manager how many were deleted."""
        voucher_group = get_object_or_404(VoucherGroup, pk=kwargs["id"])
        vouchers = selected_vouchers(voucher_group, request.POST.getlist("voucher-ids"))
        count = vouchers.count()
        if count:
            vouchers.delete()
            messages.success(
                request, pgettext_lazy("manage", "%(count)d vouchers have been deleted.") % {"count": count}
            )
        return HttpResponseRedirect(reverse("lfs_manage_voucher_group_vouchers", kwargs={"id": voucher_group.id}))


class VoucherGroupDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a voucher group."""

    template_name = "manage/voucher/delete_voucher_group.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["voucher_group"] = get_object_or_404(VoucherGroup, pk=self.kwargs["id"])
        return context


class VoucherGroupDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes voucher group with passed id."""

    model = VoucherGroup
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Voucher group and assigned vouchers have been deleted.")

    def get_success_url(self):
        return reverse("lfs_manage_voucher_groups")

    def form_valid(self, form: Form) -> HttpResponse:
        """Deletes the group and its vouchers; ``Voucher.group`` is SET_NULL, so they would stay redeemable."""
        self.object.vouchers.all().delete()
        return super().form_valid(form)

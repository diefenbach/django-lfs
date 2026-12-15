from typing import Dict, List, Tuple, Any, Optional

# django imports
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views.generic import RedirectView, TemplateView, UpdateView
from django.views.generic import CreateView, DeleteView
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.contrib import messages

# lfs imports
from lfs.manage.mixins import DirectDeleteMixin, HtmxRedirectMixin
from lfs.manage.utils import render_with_messages
from lfs.manage.method_prices import criteria_saved, price_rows, save_prices
from lfs.manage.payment_methods.forms import PaymentMethodAddForm, PaymentMethodForm, PaymentMethodPriceForm
from lfs.payment.models import PaymentMethod, PaymentMethodPrice


class ManagePaymentsView(PermissionRequiredMixin, RedirectView):
    """Dispatches to the first payment method or to the add payment method form."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        try:
            payment_method = PaymentMethod.objects.all().order_by("name")[0]
            return reverse("lfs_manage_payment_method", kwargs={"id": payment_method.id})
        except IndexError:
            return reverse("lfs_manage_no_payment_methods")


class NoPaymentMethodsView(PermissionRequiredMixin, TemplateView):
    """Displays that no payment methods exist."""

    permission_required = "core.manage_shop"
    template_name = "manage/payment_methods/no_payment_methods.html"


class PaymentMethodTabMixin:
    """Mixin for tab navigation in Payment Method views."""

    template_name = "manage/payment_methods/payment_method.html"
    tab_name: Optional[str] = None

    def get_payment_method(self) -> PaymentMethod:
        """Gets the PaymentMethod object."""
        return get_object_or_404(PaymentMethod, pk=self.kwargs["id"])

    def get_payment_methods_queryset(self):
        """Returns filtered PaymentMethods based on search parameter."""
        queryset = PaymentMethod.objects.all().order_by("name")
        search_query = self.request.GET.get("q", "").strip()

        if search_query:
            queryset = queryset.filter(name__icontains=search_query)

        return queryset

    def get_tab_context_data(self, **kwargs) -> Dict[str, Any]:
        """Get context data for PaymentMethod."""
        payment_method = getattr(self, "object", None) or self.get_payment_method()

        return {
            "payment_method": payment_method,
            "payment_methods": self.get_payment_methods_queryset(),
            "search_query": self.request.GET.get("q", ""),
            "active_tab": self.tab_name,
            "tabs": self._get_tabs(payment_method),
        }

    def _get_tabs(self, payment_method: PaymentMethod) -> List[Tuple[str, str]]:
        """Creates tab navigation URLs with search parameter."""
        search_query = self.request.GET.get("q", "").strip()

        data_url = reverse("lfs_manage_payment_method", args=[payment_method.pk])
        criteria_url = reverse("lfs_manage_payment_method_criteria", args=[payment_method.pk])
        prices_url = reverse("lfs_manage_payment_method_prices", args=[payment_method.pk])

        # Add search parameter if present
        if search_query:
            from urllib.parse import urlencode

            query_params = urlencode({"q": search_query})
            data_url += "?" + query_params
            criteria_url += "?" + query_params
            prices_url += "?" + query_params

        return [
            ("data", data_url),
            ("criteria", criteria_url),
            ("prices", prices_url),
        ]

    def _get_navigation_context(self):
        """Get navigation context for templates."""
        return {
            "search_query": self.request.GET.get("q", ""),
        }


class PaymentMethodDataView(PermissionRequiredMixin, PaymentMethodTabMixin, UpdateView):
    """View for data tab of a Payment Method."""

    model = PaymentMethod
    form_class = PaymentMethodForm
    tab_name = "data"
    help_anchor = "payment-methods-management-data"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the data tab after successful save."""
        return reverse("lfs_manage_payment_method", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "Payment method has been saved."))
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(self.get_tab_context_data())
        return ctx


class PaymentMethodCriteriaView(PermissionRequiredMixin, PaymentMethodTabMixin, TemplateView):
    """View for criteria tab of a Payment Method."""

    tab_name = "criteria"
    help_anchor = "payment-methods-management-criteria"
    template_name = "manage/payment_methods/payment_method.html"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the criteria tab."""
        return reverse("lfs_manage_payment_method_criteria", kwargs={"id": self.kwargs["id"]})

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Handles criteria saving."""
        payment_method = self.get_payment_method()
        payment_method.save_criteria(request)

        messages.success(self.request, pgettext_lazy("manage", "Criteria have been saved."))

        # Check if this is an HTMX request
        if request.headers.get("HX-Request"):
            # Return the updated criteria tab content
            return render_with_messages(request, "manage/payment_methods/tabs/_criteria.html", self.get_context_data())

        return HttpResponseRedirect(self.get_success_url())

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with criteria."""
        ctx = super().get_context_data(**kwargs)
        ctx.update(self.get_tab_context_data())

        payment_method = self.get_payment_method()

        criteria = [criterion.render(self.request) for criterion in payment_method.get_criteria()]

        ctx.update(
            {
                "criteria": criteria,
            }
        )
        return ctx


class PaymentMethodPricesView(PermissionRequiredMixin, PaymentMethodTabMixin, TemplateView):
    """The Prices tab of a payment method: the manager adds rows, edits them and marks rows for removal on the page, and
    one save with the save pill stores all of it (``lfs.manage.method_prices.save_prices``). A refused save shows the
    rows as sent with the errors at them; nothing is stored then."""

    tab_name = "prices"
    help_anchor = "payment-methods-management-prices"
    template_name = "manage/payment_methods/payment_method.html"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the prices tab."""
        return reverse("lfs_manage_payment_method_prices", kwargs={"id": self.kwargs["id"]})

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Saves the prices as sent and goes back to the tab, or shows the tab again with the errors."""
        saved, rows = save_prices(self.get_payment_method(), PaymentMethodPriceForm, request.POST)
        if not saved:
            return self.render_to_response(self.get_context_data(price_rows=rows))
        messages.success(request, pgettext_lazy("manage", "Prices have been saved."))
        return HttpResponseRedirect(self.get_success_url())

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with the rows of prices, as stored or as sent with a refused save (``price_rows``)."""
        ctx = super().get_context_data(**kwargs)
        ctx.update(self.get_tab_context_data())
        ctx.setdefault("price_rows", price_rows(self.get_payment_method(), PaymentMethodPriceForm))
        return ctx


class PaymentMethodCreateView(HtmxRedirectMixin, PermissionRequiredMixin, CreateView):
    """Provides a modal form to add a new payment method."""

    model = PaymentMethod
    form_class = PaymentMethodAddForm
    template_name = "manage/payment_methods/add_payment_method.html"
    permission_required = "core.manage_shop"

    def form_valid(self, form):
        """Saves payment method and redirects."""
        payment_method = form.save()

        messages.success(self.request, pgettext_lazy("manage", "Payment method has been created."))
        return HttpResponseRedirect(reverse("lfs_manage_payment_method", kwargs={"id": payment_method.id}))

    def get_success_url(self):
        """Return the URL to redirect to after successful form submission."""
        return reverse("lfs_manage_payment_method", kwargs={"id": self.object.id})


class PaymentMethodDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a payment method."""

    template_name = "manage/payment_methods/delete_payment_method.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["payment_method"] = get_object_or_404(PaymentMethod, pk=self.kwargs["id"])
        return context


class PaymentMethodDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes payment method with passed id."""

    model = PaymentMethod
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Payment method has been deleted.")

    def get_success_url(self):
        return reverse("lfs_manage_payment_methods")


class PaymentMethodPriceCriteriaView(PermissionRequiredMixin, TemplateView):
    """The criteria of a payment method price in the dialog of the Prices tab (opened with htmx); without htmx, the
    request leads to the Prices tab, the only page with the dialog."""

    template_name = "manage/payment_methods/payment_price_criteria_modal.html"
    permission_required = "core.manage_shop"

    def get_payment_price(self) -> PaymentMethodPrice:
        """Gets the PaymentMethodPrice object."""
        return get_object_or_404(PaymentMethodPrice, pk=self.kwargs["price_id"])

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with payment price and criteria."""
        ctx = super().get_context_data(**kwargs)
        payment_price = self.get_payment_price()

        criteria = [criterion.render(self.request) for criterion in payment_price.get_criteria()]

        ctx.update(
            {
                "payment_price": payment_price,
                "criteria": criteria,
            }
        )
        return ctx

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Return the dialog with the criteria for htmx, otherwise redirect to the Prices tab."""
        if not request.headers.get("HX-Request"):
            payment_price = self.get_payment_price()
            return HttpResponseRedirect(
                reverse("lfs_manage_payment_method_prices", kwargs={"id": payment_price.payment_method.id})
            )
        return super().get(request, *args, **kwargs)


class PaymentMethodPriceCriteriaSaveView(PermissionRequiredMixin, TemplateView):
    """Saves the criteria of a payment method price from its modal. With htmx, the answer changes only the criteria
    shown at the price on the Prices tab (``lfs.manage.method_prices.criteria_saved``), so the price changes the
    manager has not saved yet stay; without htmx, it leads to the Prices tab."""

    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Saves the criteria as sent and answers as described above."""
        payment_price = get_object_or_404(PaymentMethodPrice, pk=self.kwargs["price_id"])
        payment_price.save_criteria(request)

        messages.success(self.request, pgettext_lazy("manage", "Criteria have been saved."))

        if request.headers.get("HX-Request"):
            return criteria_saved(request, payment_price, "lfs_manage_payment_price_criteria")

        return HttpResponseRedirect(
            reverse("lfs_manage_payment_method_prices", kwargs={"id": payment_price.payment_method.id})
        )

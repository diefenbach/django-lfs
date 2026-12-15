from typing import Dict, List, Tuple, Any, Optional

# django imports
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views.generic import UpdateView, CreateView, DeleteView, RedirectView, TemplateView

# lfs imports
from lfs.manage.mixins import DirectDeleteMixin, HtmxRedirectMixin
from lfs.manage.utils import render_with_messages
from lfs.manage.method_prices import criteria_saved, price_rows, save_prices
from lfs.manage.shipping_methods.forms import ShippingMethodAddForm, ShippingMethodForm, ShippingMethodPriceForm
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice


class ManageShippingView(PermissionRequiredMixin, RedirectView):
    """Dispatches to the first shipping method or to the add shipping method form."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        try:
            shipping_method = ShippingMethod.objects.all().order_by("name")[0]
            return reverse("lfs_manage_shipping_method", kwargs={"id": shipping_method.id})
        except IndexError:
            return reverse("lfs_manage_no_shipping_methods")


class ShippingMethodTabMixin:
    """Mixin for tab navigation in Shipping Method views."""

    template_name = "manage/shipping_methods/shipping_method.html"
    tab_name: Optional[str] = None

    def get_shipping_method(self) -> ShippingMethod:
        """Gets the ShippingMethod object."""
        return get_object_or_404(ShippingMethod, pk=self.kwargs["id"])

    def get_shipping_methods_queryset(self):
        """Returns filtered ShippingMethods based on search parameter."""
        queryset = ShippingMethod.objects.all().order_by("name")
        search_query = self.request.GET.get("q", "").strip()

        if search_query:
            queryset = queryset.filter(name__icontains=search_query)

        return queryset

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Get context data for ShippingMethod."""
        ctx = super().get_context_data(**kwargs)
        shipping_method = getattr(self, "object", None) or self.get_shipping_method()

        ctx.update(
            {
                "shipping_method": shipping_method,
                "shipping_methods": self.get_shipping_methods_queryset(),
                "search_query": self.request.GET.get("q", ""),
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(shipping_method),
            }
        )
        return ctx

    def _get_tabs(self, shipping_method: ShippingMethod) -> List[Tuple[str, str]]:
        """Creates tab navigation URLs with search parameter."""
        search_query = self.request.GET.get("q", "").strip()

        data_url = reverse("lfs_manage_shipping_method", args=[shipping_method.pk])
        criteria_url = reverse("lfs_manage_shipping_method_criteria", args=[shipping_method.pk])
        prices_url = reverse("lfs_manage_shipping_method_prices", args=[shipping_method.pk])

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


class NoShippingMethodsView(PermissionRequiredMixin, TemplateView):
    """Displays that no shipping methods exist."""

    permission_required = "core.manage_shop"
    template_name = "manage/shipping_methods/no_shipping_methods.html"


class ShippingMethodDataView(PermissionRequiredMixin, ShippingMethodTabMixin, UpdateView):
    """View for data tab of a Shipping Method."""

    model = ShippingMethod
    form_class = ShippingMethodForm
    tab_name = "data"
    help_anchor = "shipping-methods-management-data"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the data tab after successful save."""
        return reverse("lfs_manage_shipping_method", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "Shipping method has been saved."))
        return response


class ShippingMethodCriteriaView(PermissionRequiredMixin, ShippingMethodTabMixin, TemplateView):
    """View for criteria tab of a Shipping Method."""

    tab_name = "criteria"
    help_anchor = "shipping-methods-management-criteria"
    template_name = "manage/shipping_methods/shipping_method.html"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the criteria tab."""
        return reverse("lfs_manage_shipping_method_criteria", kwargs={"id": self.kwargs["id"]})

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Handles criteria saving."""
        shipping_method = self.get_shipping_method()
        shipping_method.save_criteria(request)

        messages.success(self.request, pgettext_lazy("manage", "Criteria have been saved."))

        # Check if this is an HTMX request
        if request.headers.get("HX-Request"):
            # Return the updated criteria tab content
            return render_with_messages(request, "manage/shipping_methods/tabs/_criteria.html", self.get_context_data())

        return HttpResponseRedirect(self.get_success_url())

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with criteria."""
        ctx = super().get_context_data(**kwargs)
        shipping_method = self.get_shipping_method()

        criteria = [criterion.render(self.request) for criterion in shipping_method.get_criteria()]

        ctx.update(
            {
                "criteria": criteria,
            }
        )
        return ctx


class ShippingMethodPricesView(PermissionRequiredMixin, ShippingMethodTabMixin, TemplateView):
    """The Prices tab of a shipping method: the manager adds rows, edits them and marks rows for removal on the page, and
    one save with the save pill stores all of it (``lfs.manage.method_prices.save_prices``). A refused save shows the
    rows as sent with the errors at them; nothing is stored then."""

    tab_name = "prices"
    help_anchor = "shipping-methods-management-prices"
    template_name = "manage/shipping_methods/shipping_method.html"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the prices tab."""
        return reverse("lfs_manage_shipping_method_prices", kwargs={"id": self.kwargs["id"]})

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Saves the prices as sent and goes back to the tab, or shows the tab again with the errors."""
        saved, rows = save_prices(self.get_shipping_method(), ShippingMethodPriceForm, request.POST)
        if not saved:
            return self.render_to_response(self.get_context_data(price_rows=rows))
        messages.success(request, pgettext_lazy("manage", "Prices have been saved."))
        return HttpResponseRedirect(self.get_success_url())

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with the rows of prices, as stored or as sent with a refused save (``price_rows``)."""
        ctx = super().get_context_data(**kwargs)
        ctx.setdefault("price_rows", price_rows(self.get_shipping_method(), ShippingMethodPriceForm))
        return ctx


class ShippingMethodCreateView(HtmxRedirectMixin, PermissionRequiredMixin, CreateView):
    """Provides a modal form to add a new shipping method."""

    model = ShippingMethod
    form_class = ShippingMethodAddForm
    template_name = "manage/shipping_methods/add_shipping_method.html"
    permission_required = "core.manage_shop"

    def form_valid(self, form):
        """Saves shipping method and redirects."""
        shipping_method = form.save()

        messages.success(self.request, pgettext_lazy("manage", "Shipping method has been created."))
        return HttpResponseRedirect(reverse("lfs_manage_shipping_method", kwargs={"id": shipping_method.id}))

    def get_success_url(self):
        """Return the URL to redirect to after successful form submission."""
        return reverse("lfs_manage_shipping_method", kwargs={"id": self.object.id})


class ShippingMethodDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a shipping method."""

    template_name = "manage/shipping_methods/delete_shipping_method.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["shipping_method"] = get_object_or_404(ShippingMethod, pk=self.kwargs["id"])
        return context


class ShippingMethodDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes shipping method with passed id."""

    model = ShippingMethod
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Shipping method has been deleted.")

    def get_success_url(self):
        return reverse("lfs_manage_shipping_methods")


class ShippingMethodPriceCriteriaView(PermissionRequiredMixin, TemplateView):
    """The criteria of a shipping method price in the dialog of the Prices tab (opened with htmx); without htmx, the
    request leads to the Prices tab, the only page with the dialog."""

    template_name = "manage/shipping_methods/shipping_price_criteria_modal.html"
    permission_required = "core.manage_shop"

    def get_shipping_price(self) -> ShippingMethodPrice:
        """Gets the ShippingMethodPrice object."""
        return get_object_or_404(ShippingMethodPrice, pk=self.kwargs["price_id"])

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with shipping price and criteria."""
        ctx = super().get_context_data(**kwargs)
        shipping_price = self.get_shipping_price()

        criteria = [criterion.render(self.request) for criterion in shipping_price.get_criteria()]

        ctx.update(
            {
                "shipping_price": shipping_price,
                "criteria": criteria,
            }
        )
        return ctx

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Return the dialog with the criteria for htmx, otherwise redirect to the Prices tab."""
        if not request.headers.get("HX-Request"):
            shipping_price = self.get_shipping_price()
            return HttpResponseRedirect(
                reverse("lfs_manage_shipping_method_prices", kwargs={"id": shipping_price.shipping_method.id})
            )
        return super().get(request, *args, **kwargs)


class ShippingMethodPriceCriteriaSaveView(PermissionRequiredMixin, TemplateView):
    """Saves the criteria of a shipping method price from its modal. With htmx, the answer changes only the criteria
    shown at the price on the Prices tab (``lfs.manage.method_prices.criteria_saved``), so the price changes the
    manager has not saved yet stay; without htmx, it leads to the Prices tab."""

    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Saves the criteria as sent and answers as described above."""
        shipping_price = get_object_or_404(ShippingMethodPrice, pk=self.kwargs["price_id"])
        shipping_price.save_criteria(request)

        messages.success(self.request, pgettext_lazy("manage", "Criteria have been saved."))

        if request.headers.get("HX-Request"):
            return criteria_saved(request, shipping_price, "lfs_manage_shipping_price_criteria")

        return HttpResponseRedirect(
            reverse("lfs_manage_shipping_method_prices", kwargs={"id": shipping_price.shipping_method.id})
        )

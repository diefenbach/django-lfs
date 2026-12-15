from typing import Dict, List, Tuple, Any, Optional
from urllib.parse import urlencode

# django imports
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views.generic import UpdateView, CreateView, DeleteView, RedirectView, TemplateView

# lfs imports
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_PERCENTAGE
from lfs.manage.discounts.forms import DiscountForm
from lfs.manage.product_lists import offered_products, picked_products
from lfs.manage.mixins import DirectDeleteMixin, HtmxRedirectMixin
from lfs.manage.utils import render_with_messages
from lfs.marketing import product_lists


class ManageDiscountsView(PermissionRequiredMixin, RedirectView):
    """Dispatches to the first discount or to the add discount form."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        try:
            discount = Discount.objects.all().order_by("name")[0]
            return reverse("lfs_manage_discount", kwargs={"id": discount.id})
        except IndexError:
            return reverse("lfs_manage_no_discounts")


class NoDiscountsView(PermissionRequiredMixin, TemplateView):
    """Displays that no discounts exist."""

    permission_required = "core.manage_shop"
    template_name = "manage/discounts/no_discounts.html"


class DiscountTabMixin:
    """Mixin for tab navigation in Discount views."""

    template_name = "manage/discounts/discount.html"
    tab_name: Optional[str] = None

    def get_discount(self) -> Discount:
        """Gets the Discount object."""
        return get_object_or_404(Discount, pk=self.kwargs["id"])

    def get_discounts_queryset(self):
        """Returns filtered Discounts based on search parameter."""
        queryset = Discount.objects.all().order_by("name")
        search_query = self.request.GET.get("q", "").strip()

        if search_query:
            queryset = queryset.filter(name__icontains=search_query)

        return queryset

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with tab navigation and Discount."""
        ctx = super().get_context_data(**kwargs)
        discount = getattr(self, "object", None) or self.get_discount()

        ctx.update(
            {
                "discount": discount,
                "discounts": self.get_discounts_queryset(),
                "search_query": self.request.GET.get("q", ""),
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(discount),
            }
        )
        return ctx

    def _get_tabs(self, discount: Discount) -> List[Tuple[str, str]]:
        """Creates tab navigation URLs with search parameter."""
        search_query = self.request.GET.get("q", "").strip()

        data_url = reverse("lfs_manage_discount", args=[discount.pk])
        criteria_url = reverse("lfs_manage_discount_criteria", args=[discount.pk])
        products_url = reverse("lfs_manage_discount_products", args=[discount.pk])

        # Add search parameter if present
        if search_query:
            from urllib.parse import urlencode

            query_params = urlencode({"q": search_query})
            data_url += "?" + query_params
            criteria_url += "?" + query_params
            products_url += "?" + query_params

        return [
            ("data", data_url),
            ("criteria", criteria_url),
            ("products", products_url),
        ]

    def _get_navigation_context(self):
        """Get navigation context for templates."""
        return {
            "search_query": self.request.GET.get("q", ""),
        }


class DiscountDataView(PermissionRequiredMixin, DiscountTabMixin, UpdateView):
    """View for data tab of a Discount."""

    model = Discount
    form_class = DiscountForm
    tab_name = "data"
    help_anchor = "discounts-management-data"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the data tab after successful save."""
        return reverse("lfs_manage_discount", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "Discount has been saved."))
        return response


class DiscountCriteriaView(PermissionRequiredMixin, DiscountTabMixin, TemplateView):
    """View for criteria tab of a Discount."""

    tab_name = "criteria"
    help_anchor = "discounts-management-criteria"
    template_name = "manage/discounts/discount.html"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the criteria tab."""
        return reverse("lfs_manage_discount_criteria", kwargs={"id": self.kwargs["id"]})

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Handles criteria saving."""
        discount = self.get_discount()
        discount.save_criteria(request)

        messages.success(self.request, pgettext_lazy("manage", "Criteria have been saved."))

        # Check if this is an HTMX request
        if request.headers.get("HX-Request"):
            # Return the updated criteria tab content
            return render_with_messages(request, "manage/discounts/tabs/_criteria.html", self.get_context_data())

        return HttpResponseRedirect(self.get_success_url())

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with criteria."""
        ctx = super().get_context_data(**kwargs)
        discount = self.get_discount()

        criteria = [criterion.get_content_object().render(self.request) for criterion in discount.get_criteria()]

        ctx.update(
            {
                "criteria": criteria,
            }
        )
        return ctx


class DiscountProductsView(PermissionRequiredMixin, DiscountTabMixin, TemplateView):
    """Products tab of a discount: the products offered on the left, the products of the discount on the right, moved
    by drag and drop (product-lists.js) and saved at once with the save pill. A discount with products applies only to
    them, one without to the whole cart; the tab says so while the list is or will be empty.

    Both lists load page by page, so the save pill's form sends only the changes: the ids of the products added as
    "add" and of those removed as "remove"; the products of the discount that are not sent stay. Unknown or repeated
    products, a product both added and removed and invalid values are refused with 400 and nothing is stored."""

    tab_name = "products"
    help_anchor = "discounts-management-products"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Add and remove the products sent, then redirect to the tab with its products filter."""
        discount = self.get_discount()
        try:
            added = product_lists.parse_ids(request.POST.getlist("add"))
            removed = product_lists.parse_ids(request.POST.getlist("remove"))
            product_lists.change_set(discount.products, added, removed)
        except product_lists.InvalidIds as error:
            return HttpResponseBadRequest(str(error))
        messages.success(request, pgettext_lazy("manage", "The products of the discount have been saved."))
        query = {"keep-filters": "1"}
        if request.GET.get("q"):
            query["q"] = request.GET["q"]
        url = reverse("lfs_manage_discount_products", kwargs={"id": discount.pk})
        return HttpResponseRedirect(f"{url}?{urlencode(query)}")

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """A page of the discount's products, the products offered with the filters of the request, what the picked
        list shows, and the number of the discount's products for the hint that it then applies to the whole cart."""
        ctx = super().get_context_data(**kwargs)
        discount = ctx["discount"]
        picked = picked_products(self.request, discount.products.all())
        offered = offered_products(self.request, "discount_products", discount.products.values_list("pk", flat=True))
        product_lists.add_variant_options(picked["listed"] + list(offered["page"] or []))
        ctx.update(offered)
        ctx.update(picked)
        ctx.update(
            {
                "title": pgettext_lazy("manage", "Products of this discount"),
                "icon": "bi-check-circle",
                "unordered": True,
                "changes": True,
                "picked_total": discount.products.count(),
                "empty_hint": pgettext_lazy("manage", "Without products the discount applies to the whole cart."),
            }
        )
        return ctx


class DiscountCreateView(HtmxRedirectMixin, PermissionRequiredMixin, CreateView):
    """Provides a modal form to add a new discount."""

    model = Discount
    form_class = DiscountForm
    template_name = "manage/discounts/add_discount.html"
    permission_required = "core.manage_shop"

    def form_valid(self, form):
        """Saves discount and redirects."""
        discount = form.save()

        messages.success(self.request, pgettext_lazy("manage", "Discount has been created."))
        return HttpResponseRedirect(reverse("lfs_manage_discount", kwargs={"id": discount.id}))

    def get_success_url(self):
        """Return the URL to redirect to after successful form submission."""
        return reverse("lfs_manage_discount", kwargs={"id": self.object.id})


class DiscountDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a discount."""

    template_name = "manage/discounts/delete_discount.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """Add the discount and whether its value is a percentage (else an amount in the shop's currency)."""
        context = super().get_context_data(**kwargs)
        discount = get_object_or_404(Discount, pk=self.kwargs["id"])
        context["discount"] = discount
        context["is_percentage"] = discount.type == DISCOUNT_TYPE_PERCENTAGE
        return context


class DiscountDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes discount with passed id."""

    model = Discount
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Discount has been deleted.")

    def get_success_url(self):
        return reverse("lfs_manage_discounts")

from typing import Dict, Any
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import pgettext_lazy
from django.views.generic import FormView, DeleteView, RedirectView, TemplateView

from lfs.cart.models import Cart
from lfs.manage.carts.forms import CartFilterForm
from lfs.manage.carts.services import CartFilterService, CartDataService
from lfs.manage.list_ordering import ListOrdering, SetListOrderingView
from lfs.manage.load_on_scroll import LIST_PAGE_SIZE, SIDEBAR_PAGE_SIZE, LoadOnScrollMixin, get_page
from lfs.manage.mixins import DirectDeleteMixin


# The columns the cart list can be ordered by; the last modified cart comes first.
CART_ORDERING = ListOrdering(
    "cart",
    {"id": "id", "customer": "user__last_name", "modification_date": "modification_date"},
    default="modification_date",
)


class CartListView(PermissionRequiredMixin, LoadOnScrollMixin, TemplateView):
    """Shows a table view of all carts with filtering; the rows load on scroll."""

    permission_required = "core.manage_shop"
    template_name = "manage/carts/cart_list.html"
    rows_template_name = "manage/carts/_cart_rows.html"

    def get_context_data(self, **kwargs):
        """Extends context with carts and filter form."""
        ctx = super().get_context_data(**kwargs)

        # Initialize services
        filter_service = CartFilterService()
        data_service = CartDataService()

        # Get filters from session
        cart_filters = self.request.session.get("cart-filters", {})

        # Filter carts
        filtered_carts = CART_ORDERING.apply(
            filter_service.filter_carts(Cart.objects.select_related("user"), cart_filters), self.request.session
        )
        carts_page = get_page(self.request, filtered_carts, LIST_PAGE_SIZE)

        # Enrich carts with data
        carts_with_data = data_service.get_carts_with_data(carts_page, self.request)

        # Prepare filter form
        filter_form_initial = self._get_filter_form_initial(cart_filters, filter_service)
        filter_form = CartFilterForm(initial=filter_form_initial)

        ctx.update(
            {
                "carts_page": carts_page,
                "carts_with_data": carts_with_data,
                "cart_filters": cart_filters,
                "filter_form": filter_form,
                **CART_ORDERING.context(self.request.session),
            }
        )
        return ctx

    def _get_filter_form_initial(self, cart_filters, filter_service):
        """Get initial data for filter form."""
        start = None
        end = None

        if cart_filters.get("start"):
            start = filter_service.parse_iso_date(cart_filters["start"])
        if cart_filters.get("end"):
            end = filter_service.parse_iso_date(cart_filters["end"])

        return {"name": cart_filters.get("name", ""), "start": start, "end": end}


class NoCartsView(PermissionRequiredMixin, TemplateView):
    """Displays that no carts exist."""

    permission_required = "core.manage_shop"
    template_name = "manage/carts/no_carts.html"


class CartDataView(PermissionRequiredMixin, LoadOnScrollMixin, TemplateView):
    """View for data tab of a Cart, with the filtered carts beside it, which load on scroll and start at the page of
    the cart."""

    template_name = "manage/carts/cart.html"
    rows_template_name = "manage/carts/_sidebar_rows.html"
    tab_name = "data"
    permission_required = "core.manage_shop"

    def get_cart(self) -> Cart:
        """Gets the Cart object."""
        return get_object_or_404(Cart, pk=self.kwargs["id"])

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context for data tab."""
        ctx = super().get_context_data(**kwargs)

        # Initialize services
        filter_service = CartFilterService()
        data_service = CartDataService()

        # Get current cart
        cart = self.get_cart()

        # Get filters from session
        cart_filters = self.request.session.get("cart-filters", {})

        # The carts beside it
        filtered_carts = CART_ORDERING.apply(
            filter_service.filter_carts(Cart.objects.select_related("user"), cart_filters), self.request.session
        )
        carts_page = get_page(self.request, filtered_carts, SIDEBAR_PAGE_SIZE, current=cart)

        # Get enriched cart data (summary + customer) via service
        cart_data = data_service.get_carts_with_data([cart], self.request)
        cart_data = cart_data[0] if cart_data else None

        # Prepare filter form
        filter_form_initial = self._get_filter_form_initial(cart_filters, filter_service)
        filter_form = CartFilterForm(initial=filter_form_initial)

        ctx.update(
            {
                "cart": cart,
                "carts_page": carts_page,
                "active_tab": self.tab_name,
                "cart_filters": cart_filters,
                "filter_form": filter_form,
                "cart_total": cart_data["total"] if cart_data else 0,
                "cart_products": ", ".join(cart_data["products"]) if cart_data else "",
                "customer": cart_data["customer"] if cart_data else None,
                "cart_items": cart.get_items(),
            }
        )
        return ctx

    def _get_filter_form_initial(self, cart_filters, filter_service):
        """Get initial data for filter form."""
        start = None
        end = None

        if cart_filters.get("start"):
            start = filter_service.parse_iso_date(cart_filters["start"])
        if cart_filters.get("end"):
            end = filter_service.parse_iso_date(cart_filters["end"])

        return {"name": cart_filters.get("name", ""), "start": start, "end": end}


class ApplyCartFiltersView(PermissionRequiredMixin, FormView):
    """Handles filter form submissions and redirects back to cart view."""

    permission_required = "core.manage_shop"
    form_class = CartFilterForm
    template_name = "manage/carts/cart_list.html"  # Fallback template for form errors

    def get_success_url(self) -> str:
        """Redirects back to the cart view or cart list."""
        cart_id = self.kwargs.get("id")
        if cart_id:
            return reverse("lfs_manage_cart", kwargs={"id": cart_id})
        return reverse("lfs_manage_carts")

    def form_valid(self, form):
        """Saves filter data to session."""
        cart_filters = self.request.session.get("cart-filters", {})

        # Update filters
        start = form.cleaned_data.get("start")
        end = form.cleaned_data.get("end")

        filter_service = CartFilterService()
        name = form.cleaned_data.get("name", "").strip()
        if name:
            cart_filters["name"] = name
        elif "name" in cart_filters:
            del cart_filters["name"]

        if start:
            cart_filters["start"] = filter_service.format_iso_date(start)
        elif "start" in cart_filters:
            del cart_filters["start"]

        if end:
            cart_filters["end"] = filter_service.format_iso_date(end)
        elif "end" in cart_filters:
            del cart_filters["end"]

        self.request.session["cart-filters"] = cart_filters

        messages.success(self.request, pgettext_lazy("manage", "Cart filters have been updated."))
        return super().form_valid(form)


class CartDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a cart."""

    template_name = "manage/carts/delete_cart.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """Add the cart and its total, computed as on the cart's page."""
        context = super().get_context_data(**kwargs)
        cart = get_object_or_404(Cart, pk=self.kwargs["id"])
        context["cart"] = cart
        context["cart_total"] = CartDataService().get_cart_summary(cart, self.request)["total"]
        return context


class CartDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes cart with passed id."""

    model = Cart
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Cart has been deleted.")

    def get_success_url(self):
        return reverse("lfs_manage_carts")


class ResetCartFiltersView(PermissionRequiredMixin, RedirectView):
    """Resets all cart filters."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        # Clear filters from session
        if "cart-filters" in self.request.session:
            del self.request.session["cart-filters"]

        messages.success(self.request, pgettext_lazy("manage", "Cart filters have been reset."))

        # Redirect back to where we came from
        cart_id = self.request.GET.get("cart_id")
        if cart_id:
            return reverse("lfs_manage_cart", kwargs={"id": cart_id})
        else:
            return reverse("lfs_manage_carts")


class ApplyPredefinedCartFilterView(PermissionRequiredMixin, RedirectView):
    """Applies predefined date filters (today, week, month) to cart view."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        cart_id = self.kwargs.get("id")
        filter_type = self.kwargs.get("filter_type")

        now = timezone.localtime()  # the shop's day, not the UTC day (they differ around midnight)
        start_date = None

        if filter_type == "today":
            # Start of today
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
            filter_name = pgettext_lazy("manage", "Today")
        elif filter_type == "week":
            # Last 7 days including today
            start_date = (now - timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
            filter_name = pgettext_lazy("manage", "Last 7 Days")
        elif filter_type == "month":
            # Start of current month
            start_date = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            filter_name = pgettext_lazy("manage", "This Month")
        else:
            messages.error(self.request, pgettext_lazy("manage", "Invalid filter type."))
            return reverse("lfs_manage_cart", kwargs={"id": cart_id}) if cart_id else reverse("lfs_manage_carts")

        # Save only start to session (service uses half-open interval and handles missing end)
        cart_filters = self.request.session.get("cart-filters", {})
        filter_service = CartFilterService()
        cart_filters["start"] = filter_service.format_iso_date(start_date)
        # We intentionally do not set end for presets
        if "end" in cart_filters:
            del cart_filters["end"]
        self.request.session["cart-filters"] = cart_filters

        messages.success(
            self.request, pgettext_lazy("manage", "Filter applied: %(filter_name)s") % {"filter_name": filter_name}
        )

        if cart_id:
            return reverse("lfs_manage_cart", kwargs={"id": cart_id})
        else:
            return reverse("lfs_manage_carts")


class SetCartOrderingView(SetListOrderingView):
    """Orders the cart list by a column."""

    list_ordering = CART_ORDERING
    list_url_name = "lfs_manage_carts"

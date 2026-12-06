import json

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.paginator import EmptyPage, Paginator
from django.db.models import Q
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest, HttpResponseRedirect
from django.urls import reverse
from django.views.generic.base import TemplateView, View

from lfs.caching.utils import lfs_get_object_or_404
from lfs.catalog.models import Category, Product
from lfs.catalog.settings import VARIANT
from lfs.core.signals import topseller_changed
from lfs.marketing import product_lists
from lfs.marketing.models import Topseller


class ManageTopsellerView(PermissionRequiredMixin, TemplateView):
    """Main view for managing topseller products with two-column layout."""

    template_name = "manage/topsellers/topseller.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Get topseller products
        topseller = Topseller.objects.all().order_by("position")
        topseller_ids = [t.product.id for t in topseller]

        # Get filter parameters
        r = self.request.POST if self.request.method == "POST" else self.request.GET
        s = self.request.session

        # Handle filters and pagination
        if r.get("keep-filters") or r.get("page"):
            page = r.get("page", s.get("topseller_products_page", 1))
            filter_ = r.get("filter", s.get("filter"))
            category_filter = r.get("topseller_category_filter", s.get("topseller_category_filter"))
            only_active = bool(r.get("topseller_only_active", s.get("topseller_only_active")))
        else:
            page = r.get("page", 1)
            filter_ = r.get("filter")
            category_filter = r.get("topseller_category_filter")
            only_active = bool(r.get("topseller_only_active"))

        # Save current filters in session
        s["topseller_products_page"] = page
        s["filter"] = filter_
        s["topseller_category_filter"] = category_filter
        s["topseller_only_active"] = only_active

        # Build filters
        filters = Q()
        if filter_:
            filters &= Q(name__icontains=filter_)
            filters |= Q(sku__icontains=filter_)
            filters |= Q(sub_type=VARIANT) & Q(active_sku=False) & Q(parent__sku__icontains=filter_)
            filters |= Q(sub_type=VARIANT) & Q(active_name=False) & Q(parent__name__icontains=filter_)

        if only_active:
            filters &= Q(active=True)

        if category_filter:
            if category_filter == "None":
                filters &= Q(categories=None)
            elif category_filter == "All":
                pass
            else:
                category = lfs_get_object_or_404(Category, pk=category_filter)
                categories = [category]
                categories.extend(category.get_all_children())
                filters &= Q(categories__in=categories)

        # Get products (excluding already topseller ones)
        products = Product.objects.filter(filters).exclude(pk__in=topseller_ids)
        paginator = Paginator(products, 50)

        total = products.count()
        try:
            page_obj = paginator.page(page)
        except EmptyPage:
            # If the page is out of range, return 0
            page_obj = 0

        # Get all categories for filter dropdown in hierarchical structure
        categories = self._build_hierarchical_categories()

        context.update(
            {
                "topseller": topseller,
                "total": total,
                "page": page_obj,
                "paginator": paginator,
                "filter": filter_ or "",
                "category_filter": category_filter,
                "only_active": only_active,
                "categories": categories,
            }
        )

        return context

    def _build_hierarchical_categories(self):
        """Build a hierarchical list of categories with proper indentation."""
        categories = []

        def _add_category_with_children(category, level=0):
            """Recursively add category and its children with proper indentation."""
            # Create a simple object that mimics the Category model but with indented name
            indent = "&nbsp;" * 5 * level
            category_with_indent = type(
                "CategoryWithIndent",
                (),
                {"id": category.id, "name": f"{indent}{category.name}", "level": level, "category": category},
            )()
            categories.append(category_with_indent)

            # Add children recursively
            children = category.get_children().order_by("name")
            for child in children:
                _add_category_with_children(child, level + 1)

        # Start with top-level categories (no parent)
        top_level_categories = Category.objects.filter(parent=None).order_by("name")
        for category in top_level_categories:
            _add_category_with_children(category)

        return categories


class AddTopsellerView(PermissionRequiredMixin, View):
    """Adds the products checked (form fields ``product-<id>``) or dropped into the topseller list.

    The optional field ``position`` is the index in the list at which the products are inserted; without it they
    are added at the end. Unknown products, products that are already topsellers and an invalid position are
    refused with 400 and nothing is stored.
    """

    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Add the products and redirect to the topseller page, keeping the products filter."""
        try:
            product_ids = product_lists.parse_form_ids(request.POST.keys())
            position = product_lists.parse_position(request.POST.get("position"))
            product_lists.add_products(Topseller, product_ids, position)
        except product_lists.InvalidIds as error:
            return HttpResponseBadRequest(str(error))
        return _redirect_to_page()


class RemoveTopsellerView(PermissionRequiredMixin, View):
    """Removes the topsellers checked (form fields ``product-<id>`` with the topseller's id) or dragged out of the
    list, when the form field ``action`` is ``remove``. Unknown ids are refused with 400 and nothing is removed."""

    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Remove the topsellers and redirect to the topseller page, keeping the products filter."""
        if request.POST.get("action") == "remove":
            try:
                ids = product_lists.parse_form_ids(request.POST.keys())
                product_lists.remove_entries(Topseller, ids, before_delete=topseller_changed.send)
            except product_lists.InvalidIds as error:
                return HttpResponseBadRequest(str(error))
        return _redirect_to_page()


class SortTopsellerView(PermissionRequiredMixin, View):
    """Stores the order of the topsellers after they were dragged within the list.

    Expects JSON ``{"topseller_ids": [...]}`` in the new order; unknown ids are refused with 400.
    """

    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Store the new order."""
        try:
            ids = json.loads(request.body).get("topseller_ids", [])
            product_lists.sort_entries(Topseller, product_lists.parse_ids(ids))
        except (ValueError, AttributeError, TypeError) as error:
            return HttpResponseBadRequest(str(error))
        return HttpResponse()


def _redirect_to_page() -> HttpResponseRedirect:
    """Redirect to the topseller page so that it shows the products with the filters and page stored in the
    session."""
    return HttpResponseRedirect(reverse("lfs_manage_topseller") + "?keep-filters=1")

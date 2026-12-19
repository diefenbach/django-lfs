import uuid
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple, TypedDict
from urllib.parse import parse_qs, urlencode, urlparse

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db import transaction
from django.db.models import Count, Max, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views.generic import RedirectView, TemplateView, UpdateView, CreateView, DeleteView, FormView, View

from lfs.catalog.models import (
    Product,
    ProductAccessories,
    Category,
    Image,
    ProductAttachment,
    Property,
    PropertyGroup,
    PropertyOption,
    ProductPropertyValue,
    ProductsPropertiesRelation,
)
from lfs.catalog.settings import CATEGORY_VARIANT_CHEAPEST_PRICES, CATEGORY_VARIANT_DEFAULT, PRODUCT_WITH_VARIANTS
from lfs.catalog.settings import VARIANT as PRODUCT_VARIANT
from lfs.catalog.settings import PROPERTY_VALUE_TYPE_VARIANT, PROPERTY_VALUE_TYPE_FILTER, PROPERTY_SELECT_FIELD
from lfs.catalog.settings import (
    PROPERTY_NUMBER_FIELD,
    PROPERTY_TEXT_FIELD,
    PROPERTY_VALUE_TYPE_DEFAULT,
    PROPERTY_VALUE_TYPE_DISPLAY,
)
from lfs.catalog import stock
from lfs.manage.portlets.views import PortletsInlineView
from lfs.manage.dashboard.tiles import get_low_stock_threshold
from lfs.manage.list_ordering import ListOrdering, SetListOrderingView
from lfs.manage.load_on_scroll import LIST_PAGE_SIZE, SIDEBAR_PAGE_SIZE, LoadOnScrollMixin, get_page, is_rows_request
from lfs.manage.mixins import DirectDeleteMixin
from lfs.manage.product_lists import offered_products
from lfs.manage.products.services import ProductFilterService
from lfs.manage.products.tabs import get_product_tab, product_tabs

from .forms import (
    ProductFilterForm,
    CategoryVariantForm,
    DisplayTypeForm,
    ProductAddForm,
    ProductDataForm,
    ProductStockForm,
    ProductVariantCreateForm,
    SEOForm,
    VariantDataForm,
)
from lfs.core.signals import category_changed, product_changed
from lfs.core.money import round_money, to_quantity
from lfs.core.utils import atodecimal
from lfs.manage import utils as manage_utils
from lfs.caching.listeners import update_product_cache
from lfs.marketing import product_lists
from lfs.core.signals import product_removed_property_group

# The product list and the product pages (in their sidebar) each keep their own filters in the session.
PRODUCT_LIST_FILTERS = "product-filters"
PRODUCT_PAGE_FILTERS = "product-page-filters"

# The columns the product list can be ordered by; the newest product comes first.
PRODUCT_ORDERING = ListOrdering(
    "product",
    {
        "name": "name",
        "sku": "sku",
        "price": "price",
        "stock": "stock_amount",
        "active": "active",
        "creation_date": "creation_date",
    },
    default="creation_date",
)


def _sidebar_slice(products: "QuerySet[Product]", start: int, stop: int, next_page: int) -> Dict[str, Any]:
    """Return the sidebar's ``products[start:stop]`` and ``next_page``, the page to load after them (None at the end
    of the list)."""
    rows = list(products[start : stop + 1])
    size = stop - start
    return {"products": rows[:size], "next_page": next_page if len(rows) > size else None}


class ProductListView(PermissionRequiredMixin, LoadOnScrollMixin, TemplateView):
    """Shows a table view of all products with filtering; the rows load on scroll."""

    permission_required = "core.manage_shop"
    template_name = "manage/products/product_list.html"
    rows_template_name = "manage/products/_product_rows.html"

    def get_context_data(self, **kwargs):
        """Extends context with products and filter form."""
        from lfs.catalog.settings import VARIANT as PRODUCT_VARIANT, PRODUCT_TYPE_LOOKUP

        ctx = super().get_context_data(**kwargs)

        # Initialize services
        filter_service = ProductFilterService()

        # Get filters from session
        product_filters = self.request.session.get(PRODUCT_LIST_FILTERS, {})

        # Filter products
        threshold = get_low_stock_threshold(self.request.user)
        queryset = Product.objects.exclude(sub_type=PRODUCT_VARIANT)
        filtered_products = PRODUCT_ORDERING.apply(
            filter_service.filter_products(queryset, product_filters, low_stock_threshold=threshold),
            self.request.session,
        )
        products_page = get_page(self.request, filtered_products, LIST_PAGE_SIZE)
        stock_filter = _stock_filter(product_filters, threshold)
        stock_variants = (
            stock.get_stock_variants(stock_filter["rule"], [product.pk for product in products_page])
            if stock_filter
            else {}
        )

        # Enrich products with data
        products_with_data = []
        for product in products_page:
            product_data = {
                "product": product,
                "categories": ", ".join([cat.name for cat in product.categories.all()[:3]]),
                "price": product.get_price(None),  # Get price for anonymous user
                "stock": product.stock_amount if product.manage_stock_amount else None,
                "active": product.active,
                "sub_type_display": PRODUCT_TYPE_LOOKUP.get(product.sub_type, product.sub_type),
                "stock_variants": stock_variants.get(product.pk),
            }
            products_with_data.append(product_data)

        # Prepare filter form
        filter_form = ProductFilterForm(
            initial={
                "name": product_filters.get("name", ""),
                "sku": product_filters.get("sku", ""),
                "sub_type": product_filters.get("sub_type", ""),
                "price_calculator": product_filters.get("price_calculator", ""),
                "status": product_filters.get("status", ""),
                "stock": product_filters.get("stock", ""),
            }
        )

        ctx.update(
            {
                **PRODUCT_ORDERING.context(self.request.session),
                "products_page": products_page,
                "products_with_data": products_with_data,
                "product_filters": product_filters,
                "filter_form": filter_form,
                "stock_summary": _stock_summary(stock_filter, products_page.paginator.count)
                if stock_filter and not is_rows_request(self.request)
                else None,
            }
        )
        return ctx


class _StockFilter(TypedDict):
    kind: str
    rule: Q
    threshold: int


class _StockSummary(TypedDict):
    kind: str
    articles: int
    products: int
    threshold: int


def _stock_filter(product_filters: object, threshold: int) -> Optional[_StockFilter]:
    """The stock rule of the product list's stock filter (``out`` or ``low`` up to ``threshold``), None without."""
    kind = product_filters.get("stock") if isinstance(product_filters, dict) else None
    if kind == "out":
        return {"kind": kind, "rule": stock.out_of_stock(), "threshold": threshold}
    if kind == "low":
        return {"kind": kind, "rule": stock.low_stock(threshold), "threshold": threshold}
    return None


def _stock_summary(stock_filter: _StockFilter, products: int) -> _StockSummary:
    """The line above the list filtered by stock: the articles (products and variants) the filter matches, counted as
    the dashboard's stock tiles count them, in the ``products`` of the list."""
    if stock_filter["kind"] == "out":
        articles = stock.count_out_of_stock() or 0
    else:
        articles = stock.count_low_stock(stock_filter["threshold"])
    return {
        "kind": stock_filter["kind"],
        "articles": articles,
        "products": products,
        "threshold": stock_filter["threshold"],
    }


class ManageProductsView(PermissionRequiredMixin, RedirectView):
    """Redirect to the first product's data tab or to the 'no products' page."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        from lfs.catalog.settings import VARIANT as PRODUCT_VARIANT

        p = Product.objects.exclude(sub_type=PRODUCT_VARIANT).order_by("name").first()
        if p is not None:
            return reverse("lfs_manage_product_data", kwargs={"id": p.id})
        return reverse("lfs_manage_no_products")


class ProductCreateView(PermissionRequiredMixin, CreateView):
    """View for adding a new product."""

    model = Product
    form_class = ProductAddForm
    template_name = "manage/products/add_product.html"
    permission_required = "core.manage_shop"

    def form_valid(self, form):
        """Saves the product and redirects."""
        product = form.save()
        messages.success(self.request, pgettext_lazy("manage", "Product has been added."))
        response = HttpResponse()
        response["HX-Redirect"] = reverse("lfs_manage_product_data", kwargs={"id": product.id})
        return response


CORE_TAB_LABELS = {
    "data": pgettext_lazy("manage", "Data"),
    "categories": pgettext_lazy("manage", "Categories"),
    "images": pgettext_lazy("manage", "Images"),
    "attachments": pgettext_lazy("manage", "Attachments"),
    "variants": pgettext_lazy("manage", "Variants"),
    "properties": pgettext_lazy("manage", "Properties"),
    "accessories": pgettext_lazy("manage", "Accessories"),
    "related": pgettext_lazy("manage", "Related products"),
    "stock": pgettext_lazy("manage", "Stock"),
    "seo": pgettext_lazy("manage", "SEO"),
    "portlets": pgettext_lazy("manage", "Portlets"),
}


class ProductTabMixin:
    """Mixin for tab navigation in Product views (Bootstrap shell)."""

    template_name = "manage/products/product.html"
    tab_name: Optional[str] = None

    def get_product(self) -> Product:
        return get_object_or_404(Product, pk=self.kwargs["id"])

    def _get_tabs(self, product: Product) -> List[Tuple[str, str, str]]:
        """Return the product's tabs as (key, label, url): the core tabs, then those of add-ons that apply.

        The search query is kept in the URLs, so the product list stays filtered.
        """
        search_query = self.request.GET.get("q", "").strip()
        query_param = f"?q={search_query}" if search_query else ""

        keys = ["data"]
        # Only include categories tab for non-variant products
        if product.sub_type != PRODUCT_VARIANT:
            keys.append("categories")
        keys += ["images", "attachments"]
        if product.is_product_with_variants():
            keys.append("variants")
        keys += ["properties", "accessories", "related", "stock", "seo", "portlets"]

        tabs = [
            (key, CORE_TAB_LABELS[key], reverse(f"lfs_manage_product_{key}", args=[product.pk]) + query_param)
            for key in keys
        ]
        tabs += [
            (
                tab.key,
                tab.label,
                (
                    reverse(tab.url_name, args=[product.pk])
                    if tab.url_name
                    else reverse("lfs_manage_product_tab", kwargs={"id": product.pk, "key": tab.key})
                )
                + query_param,
            )
            for tab in product_tabs()
            if tab.show(self.request, product)
        ]
        return tabs

    def _get_product_filters(self) -> Dict[str, Any]:
        session = getattr(self.request, "session", None) or {}
        product_filters = session.get(PRODUCT_PAGE_FILTERS, {})
        if not isinstance(product_filters, dict):
            return {}
        return product_filters

    def _get_filter_form(self, product_filters: Dict[str, Any]) -> ProductFilterForm:
        # Own ids, as the product's form beside it has fields of the same names (name, sku, price_calculator).
        return ProductFilterForm(
            auto_id="id_filter_%s",
            initial={
                "name": product_filters.get("name", ""),
                "sku": product_filters.get("sku", ""),
                "sub_type": product_filters.get("sub_type", ""),
                "price_calculator": product_filters.get("price_calculator", ""),
                "status": product_filters.get("status", ""),
                "stock": product_filters.get("stock", ""),
            },
        )

    def _get_products_queryset(self) -> "QuerySet[Product]":
        """Return the products of the sidebar: no variants, matching the search query (``q``) and the stored filters,
        by name, each with the number of its variants (``variant_count``)."""
        q = self.request.GET.get("q", "").strip()
        variant_count = (
            Product.objects.filter(parent=OuterRef("pk"))
            .order_by()
            .values("parent")
            .annotate(n=Count("pk"))
            .values("n")
        )
        qs = Product.objects.exclude(sub_type=PRODUCT_VARIANT).annotate(
            variant_count=Coalesce(Subquery(variant_count), 0)
        )
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(sku__icontains=q))

        filter_service = ProductFilterService()
        return filter_service.filter_products(
            qs, self._get_product_filters(), low_stock_threshold=get_low_stock_threshold(self.request.user)
        ).order_by("name", "id")

    def _get_sidebar_context(self, product: Product) -> Dict[str, Any]:
        """Return the sidebar's products up to the page that lists ``product`` (its base product for a variant), the
        page to load after them, and the variants of the base product of an open variant, which the sidebar shows
        opened."""
        products = self._get_products_queryset()
        listed = product.parent if product.is_variant() and product.parent_id else product
        pages = 1
        if products.filter(pk=listed.pk).exists():
            before = products.filter(Q(name__lt=listed.name) | Q(name=listed.name, pk__lt=listed.pk)).count()
            pages = before // SIDEBAR_PAGE_SIZE + 1
        open_variants = list(listed.variants.all()) if listed != product else []
        return {
            **_sidebar_slice(products, 0, pages * SIDEBAR_PAGE_SIZE, pages + 1),
            "open_variants": open_variants,
            "product_count": products.count(),
        }

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        ctx = super().get_context_data(**kwargs)
        product = getattr(self, "object", None) or self.get_product()
        product_filters = self._get_product_filters()
        ctx.update(
            {
                "product": product,
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(product),
                "addon_tab": get_product_tab(self.tab_name),
                **self._get_sidebar_context(product),
                "search_query": self.request.GET.get("q", ""),
                "filter_form": self._get_filter_form(product_filters),
            }
        )
        return ctx


class ProductSidebarView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """Returns a further page (``page``) of the product list beside the product pages, loaded when the end of the
    list scrolls into view. It follows the search query (``q``) and the stored filters like the list does; ``id`` is
    the open product. Raises Http404 for a page that is not a number."""

    permission_required = "core.manage_shop"
    template_name = "manage/products/_sidebar_products.html"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Return the products of the page, the page after it, and what their links keep (search query, open
        product)."""
        try:
            page = max(int(self.request.GET.get("page", "1")), 1)
        except ValueError:
            raise Http404("No such page")
        start = (page - 1) * SIDEBAR_PAGE_SIZE
        return {
            "product": self.get_product(),
            "search_query": self.request.GET.get("q", ""),
            **_sidebar_slice(self._get_products_queryset(), start, start + SIDEBAR_PAGE_SIZE, page + 1),
        }


class ProductSidebarVariantsView(PermissionRequiredMixin, TemplateView):
    """Returns the variants of the product ``id`` for the product list beside the product pages, loaded when the
    product is opened there. The links keep the search query (``q``)."""

    permission_required = "core.manage_shop"
    template_name = "manage/products/_sidebar_variants.html"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Return the product's variants and the search query."""
        parent = get_object_or_404(Product, pk=self.kwargs["id"])
        return {"variants": parent.variants.all(), "product": None, "search_query": self.request.GET.get("q", "")}


class ProductAddonTabView(PermissionRequiredMixin, View):
    """Serves the product tab an add-on registered under ``key`` by handing the request to the tab's view.

    The ``core.manage_shop`` permission is checked before the tab is looked up, so a visitor without it learns nothing
    about the registered tabs. Raises Http404 if no tab is registered under ``key`` or the tab has no view (a tab
    registered with the deprecated ``url_name`` is served by the add-on's own URL).
    """

    permission_required = "core.manage_shop"

    def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Check the permission, then call the tab's view with the product's id."""
        if not self.has_permission():
            return self.handle_no_permission()
        tab = get_product_tab(kwargs["key"])
        if tab is None or tab.view is None:
            raise Http404("No such product tab.")
        return tab.view(request, id=kwargs["id"])


class ProductDataView(PermissionRequiredMixin, ProductTabMixin, UpdateView):
    """Data tab for a Product (uses correct form for product/variant)."""

    model = Product
    tab_name = "data"
    help_anchor = "products-management-data"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_form_class(self):
        obj = self.get_object()
        is_variant = (obj.sub_type == PRODUCT_VARIANT) if hasattr(obj, "sub_type") else obj.is_variant()
        return VariantDataForm if is_variant else ProductDataForm

    def form_valid(self, form):
        """Save the product, unless its type changes away from "Product with variants" while it has variants and
        the manager has not confirmed that: then show the page again with a hint, storing nothing.

        The page asks in a dialog before it sends such a change (ProductTypeChangeConfirmView); this check guards a
        post without it. The variants stay stored in any case, so switching back shows them again.
        """
        if self._type_change_needs_confirmation(form):
            # The form changed the product in memory; the page around it shows the stored one.
            self.object = self.get_object()
            return self.render_to_response(self.get_context_data(form=form, type_change_unconfirmed=True))
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "Product data has been saved."))
        return response

    def _type_change_needs_confirmation(self, form: ProductDataForm | VariantDataForm) -> bool:
        if "sub_type" not in form.changed_data or self.request.POST.get("confirm_type_change"):
            return False
        return form.initial["sub_type"] == PRODUCT_WITH_VARIANTS and self.object.variants.exists()

    def get_success_url(self) -> str:
        url = reverse("lfs_manage_product_data", kwargs={"id": self.object.pk})
        q = self.request.GET.get("q", "").strip()
        if not q:
            q = self.request.POST.get("q", "").strip()
        if not q:
            referer = self.request.META.get("HTTP_REFERER", "")
            if referer:
                parsed_referer = urlparse(referer)
                q = parse_qs(parsed_referer.query).get("q", [""])[0].strip()
        if q:
            return f"{url}?{urlencode({'q': q})}"
        return url

    def delete(self, request, *args, **kwargs):
        """Handle product deletion via POST request."""
        product = self.get_object()
        url = reverse("lfs_manage_products")  # Redirect to products overview
        if product.is_variant():
            url = reverse("lfs_manage_product_data", kwargs={"id": product.parent_id})

        product.delete()
        messages.success(request, pgettext_lazy("manage", "Product has been deleted."))
        return HttpResponseRedirect(url)

    def get(self, request, *args, **kwargs):
        """Handle GET requests - support viewing product by redirecting to public page."""
        if "view" in request.GET:
            product = self.get_object()
            url = reverse("lfs_product", kwargs={"slug": product.slug})
            return HttpResponseRedirect(url)
        return super().get(request, *args, **kwargs)


class ProductTypeChangeConfirmView(PermissionRequiredMixin, TemplateView):
    """Asks in the shared modal whether the type of a product with variants should change, naming the number of
    its variants; its button submits the data tab's form with the confirmation."""

    template_name = "manage/products/change_type.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """Add the product and the number of its variants."""
        context = super().get_context_data(**kwargs)
        product = get_object_or_404(Product, pk=self.kwargs["id"])
        context.update(product=product, variants=product.variants.count())
        return context


class ProductStockView(PermissionRequiredMixin, ProductTabMixin, UpdateView):
    """Stock tab for a Product."""

    model = Product
    form_class = ProductStockForm
    tab_name = "stock"
    help_anchor = "products-management-stock"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        # keep legacy prefix behavior used by ProductStockForm
        kwargs["prefix"] = "stock"
        return kwargs

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "Product stock data has been saved."))
        return response

    def get_success_url(self) -> str:
        return reverse("lfs_manage_product_stock", kwargs={"id": self.object.pk})


class ProductSEOView(PermissionRequiredMixin, ProductTabMixin, UpdateView):
    """SEO tab for a Product."""

    model = Product
    form_class = SEOForm
    tab_name = "seo"
    help_anchor = "products-management-seo"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "SEO data has been saved."))
        return response

    def get_success_url(self) -> str:
        return reverse("lfs_manage_product_seo", kwargs={"id": self.object.pk})


class ProductPortletsView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """Portlets tab for a Product."""

    tab_name = "portlets"
    help_anchor = "products-management-portlets"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        ctx = super().get_context_data(**kwargs)
        product = self.get_product()
        ctx["portlets"] = PortletsInlineView().get(self.request, product)
        return ctx


class NoProductsView(PermissionRequiredMixin, TemplateView):
    template_name = "manage/products/no_products.html"
    permission_required = "core.manage_shop"


class CategoryNode(TypedDict):
    """A category in the checkbox tree of the product's categories tab."""

    id: int
    name: str
    path: str  # names from the top category down to this one, joined by " › "
    checked: bool
    open: bool  # the branch is shown expanded: a category below this one is checked
    children: List["CategoryNode"]


class ProductCategoriesView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """Categories tab for a Product: the chosen categories as chips above a collapsible checkbox tree."""

    tab_name = "categories"
    help_anchor = "products-management-categories"
    permission_required = "core.manage_shop"

    def _build_tree(self, selected_ids: List[int]) -> List[CategoryNode]:
        """Return the category tree, read with a single query."""
        children_of: Dict[Optional[int], List[Category]] = {}
        for category in Category.objects.order_by("position", "name").only("id", "name", "parent_id"):
            children_of.setdefault(category.parent_id, []).append(category)

        def build(category: Category, parent_path: str) -> CategoryNode:
            path = f"{parent_path} › {category.name}" if parent_path else category.name
            children = [build(child, path) for child in children_of.get(category.id, [])]
            return {
                "id": category.id,
                "name": category.name,
                "path": path,
                "checked": category.id in selected_ids,
                "open": any(child["checked"] or child["open"] for child in children),
                "children": children,
            }

        return [build(root, "") for root in children_of.get(None, [])]

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        product = self.get_product()

        # signal that old categories changed
        for c in product.categories.all():
            category_changed.send(c)

        selected = request.POST.getlist("categories")
        product.categories.set(selected)
        product.save()

        # signal that new categories changed
        for c in product.categories.all():
            category_changed.send(c)

        messages.success(self.request, pgettext_lazy("manage", "Categories have been saved."))
        return self.get(self.request, *args, **kwargs)

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        ctx = super().get_context_data(**kwargs)
        product = self.get_product()
        selected_ids = list(product.get_categories().values_list("id", flat=True))
        ctx["category_tree"] = self._build_tree(selected_ids)
        return ctx


class ProductImagesView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """Images tab for a Product (upload + list + edit)."""

    tab_name = "images"
    help_anchor = "products-management-images"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        product = self.get_product()

        if "toggle_active_images" in request.POST:
            product.active_images = bool(request.POST.get("active_images"))
            product.save()
            product_changed.send(product, request=request)
            messages.success(self.request, pgettext_lazy("manage", "Images have been saved."))
            return self.get(request, *args, **kwargs)

        if request.FILES.getlist("files[]"):
            for file_content in request.FILES.getlist("files[]"):
                img = Image(content=product, title=file_content.name)
                img.image.save(file_content.name, file_content, save=True)

            # Refresh positions
            for i, image in enumerate(product.images.all()):
                image.position = (i + 1) * 10
                image.save()

            product_changed.send(product, request=request)
            messages.success(self.request, pgettext_lazy("manage", "Images have been added."))
            return self.get(request, *args, **kwargs)

        if request.POST.get("action") == "update":
            if manage_utils.save_sorted_items(product.images.all(), request.POST, {"title": 100, "alt": 255}):
                product_changed.send(product, request=request)
                messages.success(self.request, pgettext_lazy("manage", "Images have been saved."))
            else:
                messages.error(
                    self.request, pgettext_lazy("manage", "Deleting files must be confirmed. Nothing has been saved.")
                )

        return self.get(request, *args, **kwargs)


class ProductAttachmentsView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """Attachments tab for a Product (upload + list + edit)."""

    tab_name = "attachments"
    help_anchor = "products-management-attachments"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        product = self.get_product()

        if request.FILES.getlist("files[]"):
            # New attachments come after the stored ones, titled readably after their names.
            last = product.attachments.aggregate(last=Max("position"))["last"] or 0
            for offset, file_content in enumerate(request.FILES.getlist("files[]"), start=1):
                att = ProductAttachment(
                    product=product, title=manage_utils.upload_title(file_content.name, 100), position=last + offset
                )
                att.file.save(file_content.name, file_content, save=True)
            # Refresh positions
            for i, a in enumerate(product.attachments.all()):
                a.position = (i + 1) * 10
                a.save()
            product_changed.send(product, request=request)
            messages.success(self.request, pgettext_lazy("manage", "Attachments have been added."))
            return self.get(request, *args, **kwargs)

        if request.POST.get("action") == "update":
            attachments = product.attachments.all()
            if manage_utils.save_sorted_items(attachments, request.POST, {"title": 100, "description": None}):
                product_changed.send(product, request=request)
                messages.success(self.request, pgettext_lazy("manage", "Attachments have been saved."))
            else:
                messages.error(
                    self.request, pgettext_lazy("manage", "Deleting files must be confirmed. Nothing has been saved.")
                )

        return self.get(request, *args, **kwargs)


def _ids(values: Iterable[str]) -> List[int]:
    """The integers among ``values`` (posted ids), in their order; others are skipped."""
    ids = []
    for value in values:
        try:
            ids.append(int(value))
        except (TypeError, ValueError):
            continue
    return ids


def _variant_combinations(request: HttpRequest, product: Product) -> List[List[str]]:
    """The option combinations ("<group id>|<property id>|<option id>", group 0 for a local property) chosen in the
    "Add variants" fields ``property_<group>_<property>``: one option, "all" of them, or none (left out).

    Raises ValueError for an option that is not one of the property's.
    """
    properties = []
    for pd in product.get_variants_properties():
        prop = pd["property"]
        pg = pd["property_group"]
        pg_id = pg.pk if pg else 0  # the form names local properties property_0_<id>
        val = request.POST.get(f"property_{pg_id}_{prop.id}")
        if val == "all":
            properties.append(
                [f"{pg_id}|{prop.id}|{option.id}" for option in PropertyOption.objects.filter(property=prop.id)]
            )
        elif val in (None, ""):
            continue
        else:
            try:
                option = prop.options.get(pk=int(val))
            except (ValueError, PropertyOption.DoesNotExist):
                raise ValueError(val)
            properties.append([f"{pg_id}|{prop.id}|{option.id}"])
    return list(manage_utils.cartesian_product(*properties)) if properties else []


def _variant_option_items(product: Product) -> Set[str]:
    """Every "<group id>|<property id>|<option id>" a variant of ``product`` can have (see ``_variant_combinations``)."""
    items = set()
    for pd in product.get_variants_properties():
        pg_id = pd["property_group"].pk if pd["property_group"] else 0
        for option_id in pd["property"].options.values_list("pk", flat=True):
            items.add(f"{pg_id}|{pd['property'].pk}|{option_id}")
    return items


def _create_variant(product: Product, options: List[str]) -> Product:
    """Create a variant of ``product`` with the option combination ``options`` (see ``_variant_combinations``): its
    slug from the option names, the product's price and property groups, and its variant (and filter) values."""
    position = product.variants.count() + 1
    pvcf = ProductVariantCreateForm(options=options, product=product, data={"slug": "", "name": ""})
    pvcf.is_valid()
    variant = pvcf.save(commit=False)
    variant.price = product.price
    variant.sku = f"{product.sku}-{position}"
    variant.parent = product
    variant.variant_position = position * 10
    variant.sub_type = PRODUCT_VARIANT
    variant.save()
    for pg in product.property_groups.all():
        variant.property_groups.add(pg)
    for item in options:
        pg_id, prop_id, opt_id = item.split("|")
        pg_id = None if pg_id == "0" else pg_id
        ProductPropertyValue.objects.create(
            product=variant,
            property_group_id=pg_id,
            property_id=prop_id,
            value=opt_id,
            type=PROPERTY_VALUE_TYPE_VARIANT,
        )
        if Property.objects.get(pk=prop_id).filterable:
            ProductPropertyValue.objects.create(
                product=variant,
                property_group_id=pg_id,
                property_id=prop_id,
                value=opt_id,
                type=PROPERTY_VALUE_TYPE_FILTER,
            )
    return variant


def _options_by_property(props_dicts: List[Dict[str, Any]]) -> Dict[int, Dict[str, Dict[str, Any]]]:
    """The options of the properties of ``props_dicts`` (``Product.get_variants_properties``) by property id, then by
    option id (as string), as dicts for the selects of the variants table."""
    props_options: Dict[int, Dict[str, Dict[str, Any]]] = {}
    for o in PropertyOption.objects.filter(property__in=[pd["property"] for pd in props_dicts]):
        props_options.setdefault(o.property_id, {})[str(o.pk)] = {"id": o.pk, "name": o.name, "selected": False}
    return props_options


def _property_columns(
    props_dicts: List[Dict[str, Any]],
    props_options: Dict[int, Dict[str, Dict[str, Any]]],
    selected: Dict[int, Dict[int, str]],
) -> List[Dict[str, Any]]:
    """The property columns of one row of the variants table; ``selected`` holds the row's option id by property
    group id (0 for a local property) and property id."""
    properties = []
    for pd in props_dicts:
        prop = pd["property"]
        property_group = pd["property_group"]
        property_group_id = property_group.pk if property_group else 0
        options = {k: dict(v) for k, v in props_options.get(prop.pk, {}).items()}
        try:
            options[str(selected[property_group_id][prop.pk])]["selected"] = True
        except KeyError:  # no option chosen, or the chosen one is gone
            pass
        properties.append(
            {
                "id": prop.pk,
                "name": prop.name,
                "options": options.values(),
                "property_group_id": property_group_id,
                "property_group": property_group,
            }
        )
    return properties


def _undeliverable_default_variant(product: Product) -> Product | None:
    """The chosen default variant if it is active but not deliverable while category pages show the default variant
    (``Default``, which an unset category variant shows as, or ``Cheapest prices``, which shows its name, image and
    deliverability): the shop then shows the product as not deliverable. Otherwise None; the shop passes over an
    inactive default variant (see ``_inactive_default_variant``)."""
    variant = product.default_variant
    if product.category_variant not in (CATEGORY_VARIANT_DEFAULT, None, CATEGORY_VARIANT_CHEAPEST_PRICES):
        return None
    if variant is None or not variant.active or variant.is_deliverable():
        return None
    return variant


def _inactive_default_variant(product: Product) -> Product | None:
    """The chosen default variant if it is inactive (saved before the tab refused it, or by an import): the shop
    passes over it and shows the first deliverable variant, as with "Automatic". Otherwise None."""
    variant = product.default_variant
    return variant if variant is not None and not variant.active else None


def _makes_default_variant_inactive(request: HttpRequest, product: Product, removed_variant_ids: List[int]) -> bool:
    """Whether saving the posted Variants tab would leave the product with an inactive default variant: the chosen
    one (radio ``default_variant``; the stored one if none is posted, as a disabled radio is not) is inactive after
    the save, by its posted Active checkbox or, if its row is not posted, as stored. A stored default variant that is
    inactive already is left alone, so that it does not block saving anything else; the tab warns about it."""
    key = request.POST.get("default_variant")
    if key == "" or (key is None and product.default_variant_id is None):
        return False
    key = key if key is not None else str(product.default_variant_id)
    if key.startswith("new-"):
        return key in request.POST.getlist("variant") and not request.POST.get(f"active-{key}")
    variant = product.variants.exclude(pk__in=removed_variant_ids).filter(pk__in=_ids([key])).first()
    if variant is None:
        return False
    active = bool(request.POST.get(f"active-{key}")) if f"variant-{key}" in request.POST else variant.active
    if active:
        return False
    return not (variant.pk == product.default_variant_id and not variant.active)


class ProductVariantsView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """The variants tab of a product: its variants, the properties they vary by, and its local properties."""

    tab_name = "variants"
    help_anchor = "products-management-variants"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Run the posted ``action``: ``save`` (the save pill, see ``_save``), ``preview_variants`` (the rows of
        "Add variants", see ``_preview_variants``) or ``update_property_groups``; anything else shows the tab again.

        Actions reach only the product's own variants, its local properties and their options; ids of other objects
        are skipped.
        """
        product = self.get_product()
        action = request.POST.get("action")

        if action == "save":
            return self._save(request, product, *args, **kwargs)

        if action == "update_property_groups":
            selected_group_ids = request.POST.getlist("selected-property-groups")
            # assign/remove m2m
            for pg in PropertyGroup.objects.all():
                if str(pg.id) in selected_group_ids:
                    if not pg.products.filter(pk=product.pk).exists():
                        pg.products.add(product.pk)
                else:
                    if pg.products.filter(pk=product.pk).exists():
                        pg.products.remove(product.pk)
                        product_removed_property_group.send(sender=pg, product=product)
            update_product_cache(product)
            messages.success(self.request, pgettext_lazy("manage", "Property groups have been saved."))
            return self.get(request, *args, **kwargs)

        if action == "preview_variants":
            return self._preview_variants(request, product)

        return self.get(request, *args, **kwargs)

    def _preview_variants(self, request: HttpRequest, product: Product) -> HttpResponse:
        """Render the rows of the variants the chosen options (``property_<group>_<property>``: an option id, "all" or
        empty) would add, without creating them; combinations of a stored variant or of a row already on the page
        (``new_variant_options-<key>``) are left out. Saving the tab creates them (see ``_save``)."""
        try:
            combinations = _variant_combinations(request, product)
        except ValueError:
            messages.error(request, pgettext_lazy("manage", "Invalid option."))
            combinations = []
        staged = {value for key, value in request.POST.items() if key.startswith("new_variant_options-") and value}
        props_dicts = product.get_variants_properties()
        props_options = _options_by_property(props_dicts)
        number = product.variants.count() + len(staged)
        rows = []
        for options in combinations:
            # Sorted, local properties first, as the slug always named them (Product.get_variant sorted them).
            options = sorted(options)
            options_key = ",".join(options)
            if options_key in staged or product.has_variant(list(options), only_active=False):
                continue
            staged.add(options_key)
            number += 1
            selected: Dict[int, Dict[int, str]] = {}
            for item in options:
                pg_id, prop_id, opt_id = item.split("|")
                selected.setdefault(int(pg_id), {})[int(prop_id)] = opt_id
            rows.append(
                {
                    "id": f"new-{uuid.uuid4().hex[:8]}",
                    "new": True,
                    "options_key": options_key,
                    "active": False,
                    "slug": ProductVariantCreateForm(options=options, product=product).prepare_slug(""),
                    "sku": f"{product.sku}-{number}",
                    "name": "",
                    "price": product.price,
                    "active_price": False,
                    "active_sku": False,
                    "active_name": False,
                    "properties": _property_columns(props_dicts, props_options, selected),
                }
            )
        if rows:
            return render(request, "manage/products/tabs/_variant_rows.html", {"variants": rows})
        # Nothing to add: the answer is only the message, at the end of the page.
        if combinations or not list(messages.get_messages(request)):
            messages.info(request, pgettext_lazy("manage", "No variants have been added."))
        response = HttpResponse(render_to_string("manage/snippets/messages.html", request=request))
        response["HX-Retarget"] = "body"
        response["HX-Reswap"] = "beforeend"
        return response

    def _save(self, request: HttpRequest, product: Product, *args: Any, **kwargs: Any) -> HttpResponse:
        """Save everything the tab's save pill holds, in one go: the variants (fields, order, and those marked for
        removal), the local properties and their options (order, and those marked for removal), the default variant,
        the category variant and the display type. Properties, options and variants added on the page (keys
        ``new-<...>``) are created, all in one transaction; then the tab is loaded again.

        Removing variants, local properties or options must be ``confirmed``, and the default variant must stay
        active (see ``_makes_default_variant_inactive``); otherwise nothing is saved and the tab is shown with an
        error message.
        """
        local_rels = list(
            ProductsPropertiesRelation.objects.filter(product=product, property__local=True).select_related("property")
        )
        removed_property_ids = _ids(request.POST.getlist("remove_local_property"))
        removed_properties = [rel.property for rel in local_rels if rel.property_id in removed_property_ids]
        removed_options = PropertyOption.objects.filter(
            pk__in=_ids(request.POST.getlist("remove_local_property_option")),
            property__in=[rel.property for rel in local_rels],
        ).exclude(property__in=removed_properties)
        removed_variant_ids = _ids(request.POST.getlist("remove_variant"))
        removed_variants = product.variants.filter(pk__in=removed_variant_ids)

        if (removed_properties or removed_options.exists() or removed_variants.exists()) and not request.POST.get(
            "confirmed"
        ):
            messages.error(request, pgettext_lazy("manage", "Removing must be confirmed. Nothing has been saved."))
            return self.get(request, *args, **kwargs)

        if _makes_default_variant_inactive(request, product, removed_variant_ids):
            messages.error(
                request,
                pgettext_lazy(
                    "manage",
                    "Only an active variant can be the default variant. Choose “Automatic” or an active variant. "
                    "Nothing has been saved.",
                ),
            )
            return self.get(request, *args, **kwargs)

        with transaction.atomic():
            if removed_variants.filter(pk=product.default_variant_id).exists():
                product.default_variant = None
                product.save()
            for variant in removed_variants:
                variant.delete()
            removed_options.delete()
            for prop in removed_properties:
                prop.delete()

            # The properties and options in the order of their rows; new ones (keys "new-<n>", added on the page)
            # are created here.
            local_ids = {rel.property_id: rel for rel in local_rels}
            properties: Dict[str, Property] = {}
            position = 0
            for key in request.POST.getlist("local_property"):
                if key.startswith("new-"):
                    name = (request.POST.get(f"new_property_name-{key}") or "").strip()
                    if not name:
                        continue
                    prop = Property.objects.create(
                        name=name, title=name, type=PROPERTY_SELECT_FIELD, local=True, filterable=False
                    )
                    ProductsPropertiesRelation.objects.create(product=product, property=prop, position=position)
                    properties[key] = prop
                    position += 1
                    continue
                pk = _ids([key])
                if not pk or pk[0] not in local_ids or pk[0] in removed_property_ids:
                    continue
                rel = local_ids[pk[0]]
                properties[key] = rel.property
                if rel.position != position:
                    rel.position = position
                    rel.save()
                position += 1

            for position, key in enumerate(request.POST.getlist("local_property_option")):
                if key.startswith("new-"):
                    name = (request.POST.get(f"new_option_name-{key}") or "").strip()
                    prop = properties.get(request.POST.get(f"new_option_property-{key}", ""))
                    if name and prop is not None:
                        PropertyOption.objects.create(property=prop, name=name, position=position)
                    continue
                PropertyOption.objects.filter(pk__in=_ids([key]), property__in=properties.values()).exclude(
                    position=position
                ).update(position=position)

            # The variants by the key of their rows: stored ones by id, new ones ("new-<...>", added by
            # _preview_variants) are created here.
            # Combinations that are not the product's (a crafted form) or that a variant has by now are skipped.
            rows: Dict[str, Product] = {str(v.pk): v for v in product.variants.exclude(pk__in=removed_variant_ids)}
            option_items = _variant_option_items(product)
            for key in request.POST.getlist("variant"):
                if key.startswith("new-"):
                    options = [o for o in request.POST.get(f"new_variant_options-{key}", "").split(",") if o]
                    properties_of_options = [o.rsplit("|", 1)[0] for o in options]
                    if (
                        options
                        and set(options) <= option_items
                        and len(set(properties_of_options)) == len(options)
                        and not product.has_variant(list(options), only_active=False)
                    ):
                        rows[key] = _create_variant(product, options)

            # the variants in the order of their rows
            for i, key in enumerate(request.POST.getlist("variant")):
                if key in rows:
                    Product.objects.filter(pk=rows[key].pk).update(variant_position=(i + 1) * 10)

            # the fields of the variants
            for key in request.POST.keys():
                if key.startswith("variant-"):
                    vid = key.split("-", 1)[1]
                    if vid not in rows:
                        continue
                    variant = Product.objects.get(pk=rows[vid].pk)

                    # fields
                    slug = request.POST.get(f"slug-{vid}")
                    if slug is not None and variant.slug != slug:
                        # ensure unique slug similar to legacy
                        base_slug = slug[:80]
                        new_slug = base_slug
                        counter = 1
                        while Product.objects.exclude(pk=variant.pk).filter(slug=new_slug).exists():
                            new_slug = f"{base_slug[: (79 - len(str(counter)))]}-{counter}"
                            counter += 1
                        variant.slug = new_slug

                    name = request.POST.get(f"name-{vid}")
                    if name is not None:
                        variant.name = name

                    sku = request.POST.get(f"sku-{vid}")
                    if sku is not None:
                        variant.sku = sku

                    variant.active = bool(request.POST.get(f"active-{vid}"))
                    variant.active_price = bool(request.POST.get(f"active_price-{vid}"))
                    variant.active_sku = bool(request.POST.get(f"active_sku-{vid}"))
                    variant.active_name = bool(request.POST.get(f"active_name-{vid}"))

                    price_val = request.POST.get(f"price-{vid}")
                    if price_val is not None:
                        variant.price = _variant_price(price_val)

                    variant.save()

            # default variant; the radio "Automatic" posts "": the shop shows the first deliverable variant
            dv = request.POST.get("default_variant")
            if dv in rows:
                product.default_variant = rows[dv]
                product.save()
            elif dv == "":
                product.default_variant = None
                product.save()

            # update property values for variants
            for key, value in request.POST.items():
                if key.startswith("property-"):
                    try:
                        temp = key.split("-", 1)[1]
                        variant_id, property_group_id, property_id = temp.split("|")
                        property_group_id = int(property_group_id) or None  # 0 means a local property
                        property_id = int(property_id)
                    except ValueError:
                        continue

                    if variant_id not in rows:
                        continue
                    variant = rows[variant_id]

                    try:
                        prop = Property.objects.get(pk=property_id)
                    except Property.DoesNotExist:
                        continue

                    try:
                        ppv = ProductPropertyValue.objects.get(
                            product=variant,
                            property_id=property_id,
                            property_group_id=property_group_id,
                            type=PROPERTY_VALUE_TYPE_VARIANT,
                        )
                    except ProductPropertyValue.DoesNotExist:
                        ppv = None

                    if prop.filterable:
                        ppv_filterables = ProductPropertyValue.objects.filter(
                            product=variant,
                            property_group_id=property_group_id,
                            property_id=property_id,
                            type=PROPERTY_VALUE_TYPE_FILTER,
                        )
                    else:
                        ppv_filterables = ProductPropertyValue.objects.none()

                    if value != "":
                        is_changed = True
                        if not ppv:
                            ppv = ProductPropertyValue.objects.create(
                                product=variant,
                                property_group_id=property_group_id,
                                property_id=property_id,
                                type=PROPERTY_VALUE_TYPE_VARIANT,
                                value=value,
                            )
                        else:
                            is_changed = ppv.value != value
                            ppv.value = value
                            ppv.save()

                        if prop.filterable and is_changed:
                            ppv_filterables.delete()
                            ProductPropertyValue.objects.create(
                                product=variant,
                                property_group_id=property_group_id,
                                property_id=property_id,
                                value=value,
                                type=PROPERTY_VALUE_TYPE_FILTER,
                            )
                    elif ppv:
                        # clear
                        ppv.delete()
                        ppv_filterables.delete()

            display_type_form = DisplayTypeForm(instance=product, data=request.POST)
            if display_type_form.is_valid():
                product.variants_display_type = display_type_form.cleaned_data["variants_display_type"]
                product.save()
            category_variant_form = CategoryVariantForm(instance=product, data=request.POST)
            if category_variant_form.is_valid():
                category_variant_form.save()

        product_changed.send(product)
        messages.success(request, pgettext_lazy("manage", "Variants have been saved."))
        return HttpResponseRedirect(reverse("lfs_manage_product_variants", kwargs={"id": product.pk}))

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        ctx = super().get_context_data(**kwargs)
        product = self.get_product()

        props_dicts = product.get_variants_properties()
        props_options = _options_by_property(props_dicts)

        # selected options per variant
        product_variants = product.variants.all().order_by("variant_position")
        selected_options: Dict[int, Dict[int, Dict[int, str]]] = {}
        for pd in props_dicts:
            prop = pd["property"]
            property_group = pd["property_group"]
            property_group_id = property_group.pk if property_group else 0
            for so in ProductPropertyValue.objects.filter(
                property=prop,
                property_group=property_group,
                product__in=product_variants,
                type=PROPERTY_VALUE_TYPE_VARIANT,
            ):
                selected_groups = selected_options.setdefault(so.product_id, {})
                selected_groups.setdefault(property_group_id, {})[so.property_id] = so.value

        variants: List[Dict[str, Any]] = []
        for variant in product_variants:
            properties = _property_columns(props_dicts, props_options, selected_options.get(variant.pk, {}))
            variants.append(
                {
                    "id": variant.id,
                    "active": variant.active,
                    "slug": variant.slug,
                    "sku": variant.sku,
                    "name": variant.name,
                    "price": variant.price,
                    "active_price": variant.active_price,
                    "active_sku": variant.active_sku,
                    "active_name": variant.active_name,
                    "position": variant.variant_position,
                    "properties": properties,
                }
            )

        ctx.update(
            {
                "variants": variants,
                "default_variant_id": product.default_variant_id,
                "undeliverable_default_variant": _undeliverable_default_variant(product),
                "inactive_default_variant": _inactive_default_variant(product),
                "all_properties": props_dicts,
                "local_properties": product.get_local_properties(),
                "display_type_form": DisplayTypeForm(instance=product),
                "category_variant_form": CategoryVariantForm(instance=product),
                "variant_columns": 10 + len(props_dicts),
                # Property groups (selection)
                "shop_property_groups": [
                    {
                        "id": g.id,
                        "name": g.name,
                        "selected": g in product.property_groups.all(),
                    }
                    for g in PropertyGroup.objects.all()
                ],
            }
        )
        return ctx


class ProductListTabView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """A tab that picks products for the product by drag and drop (product-lists.js): the products offered on the
    left, the picked ones on the right, all saved at once with the save pill.

    The save pill's form sends the picked products as "products" and, for a variant, the switch whether it has its
    own list instead of its parent's (``switch``). Unknown or repeated products, the product itself and invalid values
    are refused with 400 and nothing is stored. Saving sends ``product_changed``, which clears the shop's caches."""

    permission_required = "core.manage_shop"
    switch: str
    switch_label: str
    title: str
    icon: str
    help: str
    updated: str
    quantities = False
    unordered = False

    def listed(self, product: Product) -> list[Product]:
        """The products picked for the product, in the order the tab shows them."""
        raise NotImplementedError

    def save(self, product: Product, product_ids: list[int]) -> None:
        """Store the picked products. Raises ``ValueError`` (``InvalidIds`` for ids) for values that do not fit."""
        raise NotImplementedError

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Store the picked products and the variant switch, then redirect to the tab with its products filter."""
        product = self.get_product()
        try:
            product_ids = product_lists.parse_ids(request.POST.getlist("products"))
            if product.pk in product_ids:
                raise product_lists.InvalidIds("A product cannot be picked for itself.")
            self.save(product, product_ids)
        except ValueError as error:
            return HttpResponseBadRequest(str(error))
        if product.is_variant():
            setattr(product, self.switch, bool(request.POST.get(self.switch)))
            product.save()
        product_changed.send(product)
        messages.success(request, self.updated)
        query = {"keep-filters": "1"}
        if request.GET.get("q"):
            query["q"] = request.GET["q"]
        url = reverse(f"lfs_manage_product_{self.tab_name}", kwargs={"id": product.pk})
        return HttpResponseRedirect(f"{url}?{urlencode(query)}")

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """The picked products, the products offered with the filters of the request, and what the tab shows."""
        ctx = super().get_context_data(**kwargs)
        product = ctx["product"]
        listed = self.listed(product)
        offered = offered_products(self.request, self.tab_name, [product.pk, *(p.pk for p in listed)])
        product_lists.add_variant_options(listed + list(offered["page"] or []))
        ctx.update(offered)
        ctx.update(
            {
                "listed": listed,
                "title": self.title,
                "icon": self.icon,
                "help": self.help,
                "quantities": self.quantities,
                "unordered": self.unordered,
                "switch": self.switch if product.is_variant() else None,
                "switch_label": self.switch_label,
                "switch_on": getattr(product, self.switch),
            }
        )
        return ctx


class ProductAccessoriesView(ProductListTabView):
    """Accessories tab: an ordered list of products with the quantity proposed to buy along
    (``ProductAccessories``); the form sends each quantity as "quantity-<id>", a number above 0."""

    tab_name = "accessories"
    help_anchor = "products-management-accessories"
    switch = "active_accessories"
    switch_label = pgettext_lazy("manage", "Active accessories")
    title = pgettext_lazy("manage", "Accessories")
    icon = "bi-check-circle"
    help = pgettext_lazy("manage", "Accessories are products that can be purchased together with this product.")
    updated = pgettext_lazy("manage", "Accessories have been saved.")
    quantities = True

    def listed(self, product: Product) -> list[Product]:
        """The accessories in their order, each with its quantity as ``list_quantity``."""
        entries = product.productaccessories_product.select_related("accessory__parent").order_by("position", "pk")
        listed = []
        for entry in entries:
            entry.accessory.list_quantity = entry.quantity
            listed.append(entry.accessory)
        return listed

    def save(self, product: Product, product_ids: list[int]) -> None:
        """Store the accessories in the given order with their quantities."""
        quantities = {id_: {"quantity": _quantity(self.request.POST.get(f"quantity-{id_}"))} for id_ in product_ids}
        product_lists.save_list(product.productaccessories_product, product_ids, field="accessory", values=quantities)


class ProductRelatedProductsView(ProductListTabView):
    """Related products tab: a set of products, shown by name."""

    tab_name = "related"
    help_anchor = "products-management-related-products"
    switch = "active_related_products"
    switch_label = pgettext_lazy("manage", "Active related products")
    title = pgettext_lazy("manage", "Related products")
    icon = "bi-link"
    help = pgettext_lazy("manage", "Related products are shown to customers who view this product.")
    updated = pgettext_lazy("manage", "Related products have been saved.")
    unordered = True

    def listed(self, product: Product) -> list[Product]:
        """The related products by the name shown."""
        return list(product_lists.by_shown_name(product.related_products.all()))

    def save(self, product: Product, product_ids: list[int]) -> None:
        """Store the related products."""
        product_lists.save_set(product.related_products, product_ids)


def _variant_price(value: str) -> Decimal:
    """The price of a variant as typed in the Variants tab, without sign and rounded half up to cents; 0.00 for what
    is no number or does not fit the price field."""
    field = Product._meta.get_field("price")
    try:
        price = round_money(abs(atodecimal(value)))
    except (ArithmeticError, ValueError):
        return Decimal("0.00")
    return price if price < Decimal(10) ** (field.max_digits - field.decimal_places) else Decimal("0.00")


def _quantity(value: str | None) -> Decimal:
    """The quantity of an accessory as sent by the form, to six places. Raises ``ValueError`` unless it is a number
    above 0 that fits the quantity field."""
    field = ProductAccessories._meta.get_field("quantity")
    try:
        quantity = to_quantity(Decimal(value or "nan"))
    except (ArithmeticError, ValueError) as error:
        raise ValueError(f"Invalid quantity: {value!r}") from error
    if not 0 < quantity < Decimal(10) ** (field.max_digits - field.decimal_places):
        raise ValueError(f"Invalid quantity: {value!r}")
    return quantity


def _property_values_context(
    product: Product, property_groups: Optional[Iterable[PropertyGroup]] = None
) -> Dict[str, Any]:
    """Return the property values of ``product`` that the Properties tab shows, one section per property group with a
    card for each use (default, filter and displayed values), and the options that make a variant a variant.
    ``property_groups`` are the groups to show; by default the product's (others for a group about to be added)."""
    if property_groups is None:
        property_groups = list(product.property_groups.all())
    # Generate lists of properties. For entering values.
    configurables = []
    filterables = []
    displayables = []
    product_variant_properties = []

    # Configurable
    if not product.is_product_with_variants():
        for property_group in property_groups:
            properties = []
            for prop in property_group.properties.filter(configurable=True).order_by("groupspropertiesrelation"):
                try:
                    ppv = ProductPropertyValue.objects.get(
                        property=prop,
                        property_group=property_group,
                        product=product,
                        type=PROPERTY_VALUE_TYPE_DEFAULT,
                    )
                except ProductPropertyValue.DoesNotExist:
                    ppv_value = ""
                else:
                    ppv_value = ppv.value

                # Mark selected options
                options = []
                for option in prop.options.all():
                    if str(option.id) == ppv_value:
                        selected = True
                    else:
                        selected = False

                    options.append(
                        {
                            "id": option.id,
                            "name": option.name,
                            "selected": selected,
                        }
                    )

                properties.append(
                    {
                        "id": prop.id,
                        "name": prop.name,
                        "title": prop.title,
                        "type": prop.type,
                        "options": options,
                        "display_number_field": prop.type == PROPERTY_NUMBER_FIELD,
                        "display_text_field": prop.type == PROPERTY_TEXT_FIELD,
                        "display_select_field": prop.type == PROPERTY_SELECT_FIELD,
                        "value": ppv_value,
                    }
                )

            if properties:
                configurables.append(
                    {
                        "id": property_group.id,
                        "name": property_group.name,
                        "properties": properties,
                    }
                )

        # Filterable
        for property_group in property_groups:
            properties = []
            for prop in property_group.properties.filter(filterable=True).order_by("groupspropertiesrelation"):
                # Try to get the value, if it already exists.
                ppvs = ProductPropertyValue.objects.filter(
                    property=prop, property_group=property_group, product=product, type=PROPERTY_VALUE_TYPE_FILTER
                )
                value_ids = [p.value for p in ppvs]

                # Mark selected options
                options = []
                for option in prop.options.all():
                    if str(option.id) in value_ids:
                        selected = True
                    else:
                        selected = False

                    options.append(
                        {
                            "id": option.id,
                            "name": option.name,
                            "selected": selected,
                        }
                    )

                value = ""
                if prop.type == PROPERTY_SELECT_FIELD:
                    display_select_field = True
                else:
                    display_select_field = False
                    try:
                        value = value_ids[0]
                    except IndexError:
                        pass

                properties.append(
                    {
                        "id": prop.id,
                        "name": prop.name,
                        "title": prop.title,
                        "type": prop.type,
                        "options": options,
                        "value": value,
                        "display_on_product": prop.display_on_product,
                        "display_number_field": prop.type == PROPERTY_NUMBER_FIELD,
                        "display_text_field": prop.type == PROPERTY_TEXT_FIELD,
                        "display_select_field": display_select_field,
                    }
                )
            if properties:
                filterables.append(
                    {
                        "id": property_group.id,
                        "name": property_group.name,
                        "properties": properties,
                    }
                )

        # Displayable
        for property_group in property_groups:
            properties = []
            for prop in property_group.properties.filter(display_on_product=True).order_by("groupspropertiesrelation"):
                # Try to get the value, if it already exists.
                ppvs = ProductPropertyValue.objects.filter(
                    property=prop, property_group=property_group, product=product, type=PROPERTY_VALUE_TYPE_DISPLAY
                )
                value_ids = [p.value for p in ppvs]

                # Mark selected options
                options = []
                for option in prop.options.all():
                    if str(option.id) in value_ids:
                        selected = True
                    else:
                        selected = False

                    options.append(
                        {
                            "id": option.id,
                            "name": option.name,
                            "selected": selected,
                        }
                    )

                value = ""
                if prop.type == PROPERTY_SELECT_FIELD:
                    display_select_field = True
                else:
                    display_select_field = False
                    try:
                        value = value_ids[0]
                    except IndexError:
                        pass

                properties.append(
                    {
                        "id": prop.id,
                        "name": prop.name,
                        "title": prop.title,
                        "type": prop.type,
                        "options": options,
                        "value": value,
                        "filterable": prop.filterable,
                        "display_number_field": prop.type == PROPERTY_NUMBER_FIELD,
                        "display_text_field": prop.type == PROPERTY_TEXT_FIELD,
                        "display_select_field": display_select_field,
                    }
                )

            if properties:
                displayables.append(
                    {
                        "id": property_group.id,
                        "name": property_group.name,
                        "properties": properties,
                    }
                )

    if product.is_variant():
        product_variant_properties_dict = {}
        qs = ProductPropertyValue.objects.filter(product=product, type=PROPERTY_VALUE_TYPE_VARIANT)
        for ppv in qs:
            try:
                property_option = PropertyOption.objects.get(property_id=ppv.property_id, pk=ppv.value)
                property_group_name = ppv.property_group.name if ppv.property_group_id else ""
                group_dict = product_variant_properties_dict.setdefault(
                    ppv.property_group_id or 0, {"property_group_name": property_group_name, "properties": []}
                )
                group_dict["properties"].append(property_option)
            except (ProductPropertyValue.DoesNotExist, PropertyOption.DoesNotExist):
                continue

        groups = product_variant_properties_dict.values()
        sorted_groups = sorted(groups, key=lambda group: group["property_group_name"])
        for group in sorted_groups:
            product_variant_properties.append(group)

    # One section per property group, with a card for each use that has properties in the group.
    uses = [
        (PROPERTY_VALUE_TYPE_DEFAULT, pgettext_lazy("manage", "Default values"), configurables),
        (PROPERTY_VALUE_TYPE_FILTER, pgettext_lazy("manage", "Filter values"), filterables),
        (PROPERTY_VALUE_TYPE_DISPLAY, pgettext_lazy("manage", "Displayed values"), displayables),
    ]
    sections = []
    # Each card has a slot for every property of the group that any card shows, in the group's order, empty where
    # the property is not used for the card's values, so that a property is at the same height in all cards.
    for property_group in property_groups if not product.is_product_with_variants() else []:
        cards = [
            {"type": value_type, "label": label, "properties": {p["id"]: p for p in group["properties"]}}
            for value_type, label, groups in uses
            for group in groups
            if group["id"] == property_group.id
        ]
        if not cards:
            continue
        shown = set().union(*(card["properties"] for card in cards))
        order = [
            prop_id
            for prop_id in property_group.properties.order_by("groupspropertiesrelation").values_list("id", flat=True)
            if prop_id in shown
        ]
        for card in cards:
            card["slots"] = [card["properties"].get(prop_id) for prop_id in order]
        sections.append({"id": property_group.id, "name": property_group.name, "cards": cards, "rows": len(order)})

    return {
        "property_groups": sections,
        "product_variant_properties": product_variant_properties,
    }


def _properties_tab_context(product: Product) -> Dict[str, Any]:
    """Return what the Properties tab (manage/products/tabs/_properties.html) shows of ``product``: its property
    groups with their number of properties and the values of their properties."""
    return {
        "product": product,
        "has_property_groups": PropertyGroup.objects.exists(),
        "tab_url": reverse("lfs_manage_product_properties", kwargs={"id": product.pk}),
        "assigned_groups": product.property_groups.annotate(property_count=Count("properties")),
        **_property_values_context(product),
    }


class ProductPropertiesView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """Properties tab for a Product. POST (``action=update_properties``) saves the whole tab at once: the product's
    property groups (``groups``, one per group to keep or add) and, for products without variants, its default, filter
    and displayed values of these groups (``property-<type>-<group>-<property>``), which replace the stored ones.
    Removing a group deletes the product's values for it (listener of ``product_removed_property_group``), so it
    needs ``confirmed`` (``ProductPropertyGroupRemoveConfirmView``); without it nothing is saved."""

    tab_name = "properties"
    help_anchor = "products-management-properties"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        ctx = super().get_context_data(**kwargs)
        ctx.update(_properties_tab_context(ctx["product"]))
        return ctx

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Save the property groups and the values of the tab (see the class)."""
        product = self.get_product()
        tab_url = reverse("lfs_manage_product_properties", kwargs={"id": product.pk})
        if request.POST.get("action", "") != "update_properties":
            return HttpResponseRedirect(tab_url)

        wanted = PropertyGroup.objects.filter(pk__in=[i for i in request.POST.getlist("groups") if i.isdigit()])
        removed = product.property_groups.exclude(pk__in=wanted)
        if removed.exists() and not request.POST.get("confirmed"):
            messages.error(
                request, pgettext_lazy("manage", "Removing a property group must be confirmed. Nothing has been saved.")
            )
            return HttpResponseRedirect(tab_url)

        with transaction.atomic():
            for group in removed:
                group.products.remove(product)
                product_removed_property_group.send(sender=group, product=product)
            for group in wanted:
                group.products.add(product)
            if not product.is_product_with_variants():
                self._save_values(request, product, {group.id for group in wanted})

        update_product_cache(product)
        messages.success(request, pgettext_lazy("manage", "Properties have been saved."))
        return HttpResponseRedirect(tab_url)

    def _save_values(self, request: HttpRequest, product: Product, group_ids: Set[int]) -> None:
        """Replace the product's default, filter and displayed values of the groups ``group_ids`` with the posted
        ones; values posted for other groups are ignored."""
        value_types = (PROPERTY_VALUE_TYPE_DEFAULT, PROPERTY_VALUE_TYPE_FILTER, PROPERTY_VALUE_TYPE_DISPLAY)
        ProductPropertyValue.objects.filter(
            product=product.pk, type__in=value_types, property_group__in=group_ids
        ).delete()

        for key in request.POST.keys():
            if not key.startswith("property"):
                continue

            try:
                _property, ppv_type, property_group_id, property_id = key.split("-")
                ppv_type = int(ppv_type)
                if ppv_type not in value_types or int(property_group_id) not in group_ids:
                    continue
                prop = Property.objects.get(pk=property_id)

                for value in request.POST.getlist(key):
                    if prop.is_valid_value(value):
                        # we have to use get_or_create because it is possible that we get same property values twice
                        ProductPropertyValue.objects.get_or_create(
                            product=product,
                            property_group_id=property_group_id,
                            property=prop,
                            value=value,
                            type=ppv_type,
                        )
            except (ValueError, Property.DoesNotExist):
                continue


class ProductPropertyGroupSearchView(PermissionRequiredMixin, TemplateView):
    """The property groups whose name contains ``q`` that are neither assigned to a product nor on its Properties tab
    already (``groups``, the groups the tab holds), to add one (the first ones by name; all of them for an empty
    ``q``)."""

    template_name = "manage/products/tabs/_property_group_results.html"
    permission_required = "core.manage_shop"
    limit = 10

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        ctx = super().get_context_data(**kwargs)
        product = get_object_or_404(Product, pk=self.kwargs["id"])
        groups = (
            PropertyGroup.objects.exclude(products=product)
            .exclude(pk__in=[i for i in self.request.GET.getlist("groups") if i.isdigit()])
            .filter(name__icontains=self.request.GET.get("q", "").strip())
            .order_by("name", "id")
        )
        ctx.update({"product": product, "groups": groups[: self.limit], "total": groups.count()})
        return ctx


class ProductPropertyGroupAddView(PermissionRequiredMixin, TemplateView):
    """A property group to add on the Properties tab of a product, before it is saved: its row for the list of groups
    and (out of band) the section with its cards for the values. Changes nothing; answers 404 for an unknown group
    and for one that is assigned already."""

    template_name = "manage/products/tabs/_property_group_added.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        ctx = super().get_context_data(**kwargs)
        product = get_object_or_404(Product, pk=self.kwargs["id"])
        group = get_object_or_404(
            PropertyGroup.objects.exclude(products=product).annotate(property_count=Count("properties")),
            pk=self.kwargs["group_id"],
        )
        ctx.update(
            {
                "product": product,
                "group": group,
                "tab_url": reverse("lfs_manage_product_properties", kwargs={"id": product.pk}),
                **_property_values_context(product, [group]),
            }
        )
        return ctx


class ProductPropertyGroupRemoveConfirmView(PermissionRequiredMixin, TemplateView):
    """Asks in a modal to confirm saving the Properties tab of a product while it removes property groups
    (``group``, one or more of the product's), naming how many stored values of the product each one deletes. The
    confirming button submits the tab's form with ``confirmed``."""

    template_name = "manage/products/remove_property_group.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        ctx = super().get_context_data(**kwargs)
        product = get_object_or_404(Product, pk=self.kwargs["id"])
        groups = product.property_groups.filter(
            pk__in=[i for i in self.request.GET.getlist("group") if i.isdigit()]
        ).annotate(value_count=Count("property_values", filter=Q(property_values__product=product)))
        ctx.update({"product": product, "groups": groups})
        return ctx


class ProductDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a product."""

    template_name = "manage/products/delete_product.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs):
        """Adds the product and the number of its variants, which are deleted with it."""
        context = super().get_context_data(**kwargs)
        product = get_object_or_404(Product, pk=self.kwargs["id"])
        context["product"] = product
        context["variant_count"] = product.variants.count()
        return context


class ProductDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes product with passed id, and with it its variants."""

    model = Product
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Product has been deleted.")

    def get_success_url(self):
        return reverse("lfs_manage_products_list")


def _url_with_search_query(request, url: str) -> str:
    """Append the live search query `q` from GET, POST, or referer."""
    q = request.GET.get("q", "").strip()
    if not q:
        q = request.POST.get("q", "").strip()
    if not q:
        referer = request.META.get("HTTP_REFERER", "")
        if referer:
            q = parse_qs(urlparse(referer).query).get("q", [""])[0].strip()
    if q:
        return f"{url}?{urlencode({'q': q})}"
    return url


def _filters_key(kwargs: Dict[str, Any]) -> str:
    """Return the session key of the filters a filter view changes: those of the product pages when it was called
    for a product (``id``), else those of the product list."""
    return PRODUCT_PAGE_FILTERS if "id" in kwargs else PRODUCT_LIST_FILTERS


class ApplyProductFiltersView(PermissionRequiredMixin, FormView):
    """Handles filter form submissions and redirects back to product view."""

    permission_required = "core.manage_shop"
    form_class = ProductFilterForm

    FILTER_KEYS = ("name", "sku", "sub_type", "price_calculator", "status", "stock")

    def form_valid(self, form):
        """Save submitted filters to session and redirect."""
        session_key = _filters_key(self.kwargs)
        filters = dict(self.request.session.get(session_key) or {})
        submitted_data = getattr(form, "data", None)

        for key in self.FILTER_KEYS:
            if submitted_data is not None and key not in submitted_data:
                continue
            value = form.cleaned_data.get(key) or ""
            if isinstance(value, str):
                value = value.strip()
            if value:
                filters[key] = value
            else:
                filters.pop(key, None)

        self.request.session[session_key] = filters

        # Determine redirect URL based on current context
        if "id" in self.kwargs:
            url = reverse("lfs_manage_product_data", kwargs={"id": self.kwargs["id"]})
        else:
            url = reverse("lfs_manage_products_list")
        return HttpResponseRedirect(_url_with_search_query(self.request, url))

    def form_invalid(self, form):
        """Handle invalid form - redirect back with error."""
        messages.error(self.request, pgettext_lazy("manage", "Invalid filter data."))
        if "id" in self.kwargs:
            url = reverse("lfs_manage_product_data", kwargs={"id": self.kwargs["id"]})
        else:
            url = reverse("lfs_manage_products_list")
        return HttpResponseRedirect(_url_with_search_query(self.request, url))


class SetProductOrderingView(SetListOrderingView):
    """Orders the product list by a column."""

    list_ordering = PRODUCT_ORDERING
    list_url_name = "lfs_manage_products_list"


class ResetProductFiltersView(PermissionRequiredMixin, RedirectView):
    """Resets all product filters."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        """Reset filters and redirect."""
        self.request.session.pop(_filters_key(self.kwargs), None)

        # Determine redirect URL based on current context
        if "id" in self.kwargs:
            url = reverse("lfs_manage_product_data", kwargs={"id": self.kwargs["id"]})
        else:
            url = reverse("lfs_manage_products_list")
        return _url_with_search_query(self.request, url)

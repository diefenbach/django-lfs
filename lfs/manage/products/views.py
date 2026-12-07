from typing import Any, Dict, Iterable, List, Optional, Set, Tuple, TypedDict
from urllib.parse import parse_qs, urlencode, urlparse

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db import transaction
from django.db.models import Count, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import RedirectView, TemplateView, UpdateView, CreateView, DeleteView, FormView, View

from lfs.catalog.models import (
    Product,
    Category,
    Image,
    ProductAttachment,
    Property,
    PropertyGroup,
    PropertyOption,
    ProductPropertyValue,
    ProductsPropertiesRelation,
)
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS
from lfs.catalog.settings import VARIANT as PRODUCT_VARIANT
from lfs.catalog.settings import PROPERTY_VALUE_TYPE_VARIANT, PROPERTY_VALUE_TYPE_FILTER, PROPERTY_SELECT_FIELD
from lfs.catalog.settings import (
    PROPERTY_NUMBER_FIELD,
    PROPERTY_TEXT_FIELD,
    PROPERTY_VALUE_TYPE_DEFAULT,
    PROPERTY_VALUE_TYPE_DISPLAY,
)
from lfs.manage.portlets.views import PortletsInlineView
from lfs.manage.mixins import DirectDeleteMixin
from lfs.manage.products.services import ProductFilterService
from lfs.manage.products.tabs import get_product_tab, product_tabs

from .forms import (
    ProductFilterForm,
    CategoryVariantForm,
    DefaultVariantForm,
    DisplayTypeForm,
    ProductAddForm,
    ProductDataForm,
    ProductStockForm,
    ProductVariantCreateForm,
    SEOForm,
    VariantDataForm,
)
from lfs.core.signals import category_changed, product_changed
from lfs.core.utils import atof
from lfs.manage import utils as manage_utils
from lfs.caching.listeners import update_product_cache
from lfs.core.signals import product_removed_property_group

# The product list and the product pages (in their sidebar) each keep their own filters in the session.
PRODUCT_LIST_FILTERS = "product-filters"
PRODUCT_PAGE_FILTERS = "product-page-filters"

# The product list beside the product pages (the sidebar) loads this many products at a time.
SIDEBAR_PAGE_SIZE = 50


def _sidebar_slice(products: "QuerySet[Product]", start: int, stop: int, next_page: int) -> Dict[str, Any]:
    """Return the sidebar's ``products[start:stop]`` and ``next_page``, the page to load after them (None at the end
    of the list)."""
    rows = list(products[start : stop + 1])
    size = stop - start
    return {"products": rows[:size], "next_page": next_page if len(rows) > size else None}


class ProductListView(PermissionRequiredMixin, TemplateView):
    """Shows a table view of all products with filtering and pagination."""

    permission_required = "core.manage_shop"
    template_name = "manage/products/product_list.html"

    def get_context_data(self, **kwargs):
        """Extends context with products and filter form."""
        from django.core.paginator import Paginator
        from lfs.catalog.settings import VARIANT as PRODUCT_VARIANT, PRODUCT_TYPE_LOOKUP

        ctx = super().get_context_data(**kwargs)

        # Initialize services
        filter_service = ProductFilterService()

        # Get filters from session
        product_filters = self.request.session.get(PRODUCT_LIST_FILTERS, {})

        # Filter products
        queryset = Product.objects.exclude(sub_type=PRODUCT_VARIANT).order_by("-creation_date")
        filtered_products = filter_service.filter_products(queryset, product_filters)

        # Paginate products
        paginator = Paginator(filtered_products, 22)
        page_number = self.request.GET.get("page", 1)
        products_page = paginator.get_page(page_number)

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
                "products_page": products_page,
                "products_with_data": products_with_data,
                "product_filters": product_filters,
                "filter_form": filter_form,
            }
        )
        return ctx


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
        messages.success(self.request, _("Product has been added."))
        response = HttpResponse()
        response["HX-Redirect"] = reverse("lfs_manage_product_data", kwargs={"id": product.id})
        return response


CORE_TAB_LABELS = {
    "data": _("Data"),
    "categories": _("Categories"),
    "images": _("Images"),
    "attachments": _("Attachments"),
    "variants": _("Variants"),
    "properties": _("Properties"),
    "accessories": _("Accessories"),
    "related": _("Related products"),
    "stock": _("Stock"),
    "seo": _("SEO"),
    "portlets": _("Portlets"),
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
        return filter_service.filter_products(qs, self._get_product_filters()).order_by("name", "id")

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
        return {**_sidebar_slice(products, 0, pages * SIDEBAR_PAGE_SIZE, pages + 1), "open_variants": open_variants}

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
        messages.success(self.request, _("Product data has been saved."))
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
        messages.success(request, _("Product has been deleted."))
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
        messages.success(self.request, _("Product stock data has been saved."))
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
        messages.success(self.request, _("SEO data has been saved."))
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

        messages.success(self.request, _("Categories have been saved."))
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
            messages.success(self.request, _("Active images has been updated."))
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
            messages.success(self.request, _("Images have been added."))
            return self.get(request, *args, **kwargs)

        # Update/delete
        action = request.POST.get("action")
        if action == "delete":
            deleted = 0
            for key in request.POST.keys():
                if key.startswith("delete-"):
                    img_id = key.split("-", 1)[1]
                    try:
                        product.images.get(pk=img_id).delete()
                        deleted += 1
                    except Image.DoesNotExist:
                        pass
            if deleted:
                messages.success(self.request, _("Images have been deleted."))
        elif action == "update":
            for key, value in request.POST.items():
                if key.startswith("title-") or key.startswith("alt-") or key.startswith("position-"):
                    field, img_id = key.split("-", 1)
                    try:
                        img = product.images.get(pk=img_id)
                    except Image.DoesNotExist:
                        continue
                    if field == "title":
                        img.title = value
                    elif field == "alt":
                        img.alt = value
                    elif field == "position":
                        img.position = value
                    img.save()
            # Refresh positions
            for i, image in enumerate(product.images.all()):
                image.position = (i + 1) * 10
                image.save()
            product_changed.send(product, request=request)
            messages.success(self.request, _("Images have been updated."))

        return self.get(request, *args, **kwargs)


class ProductAttachmentsView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """Attachments tab for a Product (upload + list + edit)."""

    tab_name = "attachments"
    help_anchor = "products-management-attachments"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        product = self.get_product()

        if request.FILES.getlist("files[]"):
            for file_content in request.FILES.getlist("files[]"):
                att = ProductAttachment(product=product, title=file_content.name[:50])
                att.file.save(file_content.name, file_content, save=True)
            # Refresh positions
            for i, a in enumerate(product.attachments.all()):
                a.position = (i + 1) * 10
                a.save()
            product_changed.send(product, request=request)
            messages.success(self.request, _("Attachments have been added."))
            return self.get(request, *args, **kwargs)

        action = request.POST.get("action")
        if action == "delete":
            deleted = 0
            for key in request.POST.keys():
                if key.startswith("delete-"):
                    att_id = key.split("-", 1)[1]
                    try:
                        product.attachments.get(pk=att_id).delete()
                        deleted += 1
                    except ProductAttachment.DoesNotExist:
                        pass
            if deleted:
                messages.success(self.request, _("Attachment has been deleted."))
        elif action == "update":
            for att in product.attachments.all():
                att.title = request.POST.get(f"title-{att.id}", att.title)[:50]
                att.position = request.POST.get(f"position-{att.id}", att.position)
                att.description = request.POST.get(f"description-{att.id}", att.description)
                att.save()
            # Refresh positions
            for i, a in enumerate(product.attachments.all()):
                a.position = (i + 1) * 10
                a.save()
            product_changed.send(product, request=request)
            messages.success(self.request, _("Attachment has been updated."))

        return self.get(request, *args, **kwargs)


class ProductVariantsView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """The variants tab of a product: its variants, the properties they vary by, and its local properties."""

    tab_name = "variants"
    help_anchor = "products-management-variants"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Run the posted ``action`` on the product and show the tab again.

        Actions reach only the product's own variants, its local properties and their options; ids of other objects
        are skipped, or answered with an error message where a single object is addressed.
        """
        product = self.get_product()
        action = request.POST.get("action")

        if action == "delete":
            # delete selected variants
            to_delete = []
            for key in request.POST.keys():
                if key.startswith("delete-"):
                    try:
                        to_delete.append(int(key.split("-", 1)[1]))
                    except ValueError:
                        continue
            for v in product.variants.filter(pk__in=to_delete):
                if product.default_variant_id == v.id:
                    product.default_variant = None
                    product.save()
                v.delete()
            messages.success(self.request, _("Variants have been deleted."))
            return self.get(request, *args, **kwargs)

        if action == "update":
            # update variants
            for key in request.POST.keys():
                if key.startswith("variant-"):
                    try:
                        vid = int(key.split("-", 1)[1])
                    except ValueError:
                        continue
                    try:
                        variant = product.variants.get(pk=vid)
                    except Product.DoesNotExist:
                        continue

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

                    pos = request.POST.get(f"position-{vid}")
                    try:
                        variant.variant_position = int(pos)
                    except (TypeError, ValueError):
                        pass

                    price_val = request.POST.get(f"price-{vid}")
                    if price_val is not None:
                        try:
                            variant.price = abs(atof(str(price_val)))
                        except (TypeError, ValueError):
                            variant.price = 0.0

                    variant.save()

            # default variant
            dv = request.POST.get("default_variant")
            if dv:
                try:
                    product.default_variant = product.variants.get(pk=int(dv))
                    product.save()
                except (TypeError, ValueError, Product.DoesNotExist):
                    pass

            # update property values for variants
            for key, value in request.POST.items():
                if key.startswith("property-"):
                    try:
                        temp = key.split("-", 1)[1]
                        variant_id, property_group_id, property_id = temp.split("|")
                        variant_id = int(variant_id)
                        property_group_id = int(property_group_id) or None  # 0 means a local property
                        property_id = int(property_id)
                    except ValueError:
                        continue

                    try:
                        variant = product.variants.get(pk=variant_id)
                    except Product.DoesNotExist:
                        continue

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

            # normalize positions
            for i, variant in enumerate(product.variants.order_by("variant_position", "pk")):
                variant.variant_position = (i + 1) * 10
                variant.save()

            product_changed.send(product)
            messages.success(self.request, _("Variants have been saved."))
            return self.get(request, *args, **kwargs)

        if action == "edit_sub_type":
            form = DisplayTypeForm(instance=product, data=request.POST)
            if form.is_valid():
                product.variants_display_type = form.cleaned_data.get(
                    "variants_display_type", product.variants_display_type
                )
                product.save()
                product_changed.send(product)
                messages.success(self.request, _("Sub type has been saved."))
            return self.get(request, *args, **kwargs)

        if action == "update_category_variant":
            form = CategoryVariantForm(instance=product, data=request.POST)
            if form.is_valid():
                form.save()
                product_changed.send(product)
                messages.success(self.request, _("Category variant has been saved."))
            return self.get(request, *args, **kwargs)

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
            messages.success(self.request, _("Property groups have been updated."))
            return self.get(request, *args, **kwargs)

        if action == "add_variants":
            # Build cartesian set from selected property options
            all_properties = product.get_variants_properties()
            properties = []
            for pd in all_properties:
                prop = pd["property"]
                pg = pd["property_group"]
                pg_id = pg.pk if pg else 0  # the form names local properties property_0_<id>
                key = f"property_{pg_id}_{prop.id}"
                val = request.POST.get(key)
                if val == "all":
                    tmp = []
                    for option in PropertyOption.objects.filter(property=prop.id):
                        tmp.append(f"{pg_id}|{prop.id}|{option.id}")
                    properties.append(tmp)
                elif val in (None, ""):
                    continue
                else:
                    try:
                        option = prop.options.get(pk=int(val))
                    except (ValueError, PropertyOption.DoesNotExist):
                        messages.error(self.request, _("Invalid option."))
                        return self.get(request, *args, **kwargs)
                    properties.append([f"{pg_id}|{prop.id}|{option.id}"])

            added_count = 0
            variants_count = product.variants.count()
            for i, options in enumerate(manage_utils.cartesian_product(*properties)) if properties else []:
                # skip if variant already exists (legacy check)
                if getattr(product, "has_variant", None) and product.has_variant(options, only_active=False):
                    continue
                pvcf = ProductVariantCreateForm(options=options, product=product, data=request.POST)
                if pvcf.is_valid():
                    variant = pvcf.save(commit=False)
                    variant.price = product.price
                    variant.sku = f"{product.sku}-{variants_count + i + 1}"
                    variant.parent = product
                    variant.variant_position = (variants_count + i + 1) * 10
                    variant.sub_type = PRODUCT_VARIANT
                    variant.save()
                    added_count += 1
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
            product_changed.send(product)
            if added_count:
                messages.success(self.request, _("Variants have been added."))
            else:
                messages.info(self.request, _("No variants have been added."))
            return self.get(request, *args, **kwargs)

        if action == "add_local_property":
            name = (request.POST.get("name") or "").strip()
            if name:
                prop = Property(name=name, title=name, type=PROPERTY_SELECT_FIELD)
                prop.local = True
                prop.filterable = False
                prop.save()
                ppr = ProductsPropertiesRelation(product=product, property=prop, position=999)
                ppr.save()
                # refresh positions
                for i, ppr in enumerate(product.productsproperties.all()):
                    ppr.position = i
                    ppr.save()
                product_changed.send(product)
                messages.success(self.request, _("Property has been added."))
            else:
                messages.error(self.request, _("Invalid data. Correct it and try again."))
            return self.get(request, *args, **kwargs)

        if action == "delete_local_property":
            try:
                prop = product.properties.get(pk=int(request.POST.get("property_id")), local=True)
            except (TypeError, ValueError, Property.DoesNotExist):
                messages.error(self.request, _("Invalid property."))
                return self.get(request, *args, **kwargs)
            prop.delete()
            product_changed.send(product)
            messages.success(self.request, _("Property has been deleted."))
            return self.get(request, *args, **kwargs)

        if action == "add_local_property_option":
            prop_id = request.POST.get("property_id")
            names = (request.POST.get("option_names") or "").strip()
            if not prop_id or not names:
                messages.error(self.request, _("Invalid data. Correct it and try again."))
                return self.get(request, *args, **kwargs)
            try:
                prop = product.properties.get(pk=int(prop_id), local=True)
            except (ValueError, Property.DoesNotExist):
                messages.error(self.request, _("Invalid property."))
                return self.get(request, *args, **kwargs)
            position = 999
            for name in [x.strip() for x in names.split(",") if x.strip()]:
                po = PropertyOption(name=name, property=prop, position=position)
                po.save()
                position += 1
            # normalize positions
            for i, opt in enumerate(PropertyOption.objects.filter(property=prop).order_by("position", "pk")):
                opt.position = i
                opt.save()
            product_changed.send(product)
            messages.success(self.request, _("Option has been added."))
            return self.get(request, *args, **kwargs)

        if action == "delete_local_property_option":
            try:
                option = PropertyOption.objects.get(
                    pk=int(request.POST.get("option_id")), property__in=product.properties.filter(local=True)
                )
            except (TypeError, ValueError, PropertyOption.DoesNotExist):
                messages.error(self.request, _("Invalid option."))
                return self.get(request, *args, **kwargs)
            option.delete()
            product_changed.send(product)
            messages.success(self.request, _("Option has been deleted."))
            return self.get(request, *args, **kwargs)

        if action == "move_local_property":
            direction = request.POST.get("direction")
            try:
                ppr = ProductsPropertiesRelation.objects.get(
                    product=product, property_id=int(request.POST.get("property_id")), property__local=True
                )
            except (TypeError, ValueError, ProductsPropertiesRelation.DoesNotExist):
                messages.error(self.request, _("Invalid property."))
                return self.get(request, *args, **kwargs)
            if direction == "up":
                ppr.position = (ppr.position or 0) - 3
            else:
                ppr.position = (ppr.position or 0) + 3
            ppr.save()
            # normalize
            for i, rel in enumerate(
                ProductsPropertiesRelation.objects.filter(product=product).order_by("position", "pk")
            ):
                rel.position = i * 2
                rel.save()
            product_changed.send(product)
            return self.get(request, *args, **kwargs)

        return self.get(request, *args, **kwargs)

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        ctx = super().get_context_data(**kwargs)
        product = self.get_product()

        # prepare properties and options
        props_dicts = product.get_variants_properties()
        all_props = [pd["property"] for pd in props_dicts]
        props_options: Dict[int, Dict[str, Dict[str, Any]]] = {}
        for o in PropertyOption.objects.filter(property__in=all_props):
            props_options.setdefault(o.property_id, {})
            props_options[o.property_id][str(o.pk)] = {"id": o.pk, "name": o.name, "selected": False}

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
            properties = []
            for pd in props_dicts:
                prop = pd["property"]
                property_group = pd["property_group"]
                property_group_id = property_group.pk if property_group else 0

                options = {k: dict(v) for k, v in props_options.get(prop.pk, {}).items()}
                try:
                    sop = selected_options[variant.pk][property_group_id][prop.pk]
                    options[str(sop)]["selected"] = True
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
                "all_properties": props_dicts,
                "local_properties": product.get_local_properties(),
                "display_type_form": DisplayTypeForm(instance=product),
                "default_variant_form": DefaultVariantForm(instance=product),
                "category_variant_form": CategoryVariantForm(instance=product),
                "variant_columns": 9 + len(props_dicts),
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


class ProductAccessoriesView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """Accessories tab (Bootstrap, non-AJAX)."""

    tab_name = "accessories"
    help_anchor = "products-management-accessories"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        from lfs.catalog.models import ProductAccessories

        product = self.get_product()
        action = request.POST.get("action")

        if action == "toggle_active":
            product.active_accessories = bool(request.POST.get("active_accessories"))
            product.save()
            product_changed.send(product)
            # For HTMX requests, don't show success message to avoid page disruption
            if not request.headers.get("HX-Request"):
                messages.success(self.request, _("Accessories have been updated."))
            return self.get(request, *args, **kwargs)

        if action == "add":
            selected_ids = [k.split("-", 1)[1] for k in request.POST.keys() if k.startswith("product-")]
            for sid in selected_ids:
                try:
                    acc = Product.objects.get(pk=sid)
                except Product.DoesNotExist:
                    continue
                ProductAccessories.objects.get_or_create(product=product, accessory=acc)

            # refresh positions
            for i, pa in enumerate(ProductAccessories.objects.filter(product=product).order_by("position", "pk")):
                pa.position = (i + 1) * 10
                pa.save()
            product_changed.send(product)
            # For HTMX requests, don't show success message to avoid page disruption
            if not request.headers.get("HX-Request"):
                messages.success(self.request, _("Accessories have been added."))
            return self.get(request, *args, **kwargs)

        if action == "remove":
            selected_ids = [k.split("-", 1)[1] for k in request.POST.keys() if k.startswith("accessory-")]
            from lfs.catalog.models import ProductAccessories as PA

            PA.objects.filter(product=product, accessory_id__in=selected_ids).delete()
            # refresh positions
            for i, pa in enumerate(PA.objects.filter(product=product).order_by("position", "pk")):
                pa.position = (i + 1) * 10
                pa.save()
            product_changed.send(product)
            # For HTMX requests, don't show success message to avoid page disruption
            if not request.headers.get("HX-Request"):
                messages.success(self.request, _("Accessories have been removed."))
            return self.get(request, *args, **kwargs)

        if action == "save":
            from lfs.catalog.models import ProductAccessories as PA

            for pa in PA.objects.filter(product=product):
                qty = request.POST.get(f"quantity-{pa.accessory_id}")
                pos = request.POST.get(f"position-{pa.accessory_id}")
                if qty is not None:
                    try:
                        pa.quantity = int(qty)
                    except (TypeError, ValueError):
                        pass
                if pos is not None:
                    try:
                        pa.position = int(pos)
                    except (TypeError, ValueError):
                        pass
                pa.save()
            # normalize positions
            for i, pa in enumerate(PA.objects.filter(product=product).order_by("position", "pk")):
                pa.position = (i + 1) * 10
                pa.save()
            product_changed.send(product)
            # For HTMX requests, don't show success message to avoid page disruption
            if not request.headers.get("HX-Request"):
                messages.success(self.request, _("Accessories have been updated."))
            return self.get(request, *args, **kwargs)

        return self.get(request, *args, **kwargs)

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        from django.core.paginator import Paginator
        from django.db.models import Prefetch, Q
        from lfs.catalog.models import ProductAccessories as PA

        ctx = super().get_context_data(**kwargs)
        product = self.get_product()

        # Handle both GET and POST parameters for HTMX compatibility
        request_data = (
            self.request.POST
            if self.request.method == "POST" and self.request.POST.get("keep-filters")
            else self.request.GET
        )

        filter_q = request_data.get("filter", "").strip()
        try:
            amount = int(request_data.get("amount", 25))
        except (TypeError, ValueError):
            amount = 25
        page_num = request_data.get("page", 1)

        product_accessories = PA.objects.filter(product=product).select_related("accessory").order_by("position", "pk")
        accessory_ids = list(product_accessories.values_list("accessory_id", flat=True))

        filters = Q()
        if filter_q:
            matching_parent_ids = (
                Product.objects.filter(sub_type=PRODUCT_VARIANT)
                .filter(
                    Q(name__icontains=filter_q)
                    | Q(sku__icontains=filter_q)
                    | Q(parent__name__icontains=filter_q)
                    | Q(parent__sku__icontains=filter_q)
                )
                .values_list("parent_id", flat=True)
            )
            filters &= Q(name__icontains=filter_q) | Q(sku__icontains=filter_q) | Q(pk__in=matching_parent_ids)

        available_qs = (
            Product.objects.filter(filters)
            .exclude(sub_type=PRODUCT_VARIANT)
            .exclude(pk=product.pk)
            .exclude(pk__in=accessory_ids)
            .prefetch_related(
                Prefetch(
                    "variants",
                    queryset=Product.objects.exclude(pk__in=accessory_ids)
                    .exclude(pk=product.pk)
                    .order_by("variant_position", "pk"),
                    to_attr="available_variants",
                )
            )
            .order_by("name")
        )
        paginator = Paginator(available_qs, amount)
        available_page = paginator.get_page(page_num)

        ctx.update(
            {
                "product_accessories": product_accessories,
                "filter": filter_q,
                "amount": amount,
                "page_sizes": [10, 25, 50, 100],
                "available_page": available_page,
                "available_paginator": paginator,
            }
        )
        return ctx


class ProductRelatedProductsView(PermissionRequiredMixin, ProductTabMixin, TemplateView):
    """Related products tab (Bootstrap, non-AJAX)."""

    tab_name = "related"
    help_anchor = "products-management-related-products"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        product = self.get_product()
        action = request.POST.get("action")

        if action == "toggle_active":
            product.active_related_products = bool(request.POST.get("active_related_products"))
            product.save()
            product_changed.send(product)
            # For HTMX requests, don't show success message to avoid page disruption
            if not request.headers.get("HX-Request"):
                messages.success(self.request, _("Related products have been updated."))
            return self.get(request, *args, **kwargs)

        if action == "add":
            selected_ids = [k.split("-", 1)[1] for k in request.POST.keys() if k.startswith("product-")]
            for sid in selected_ids:
                try:
                    rp = Product.objects.get(pk=sid)
                except Product.DoesNotExist:
                    continue
                product.related_products.add(rp)
            product.save()
            product_changed.send(product)
            # For HTMX requests, don't show success message to avoid page disruption
            if not request.headers.get("HX-Request"):
                messages.success(self.request, _("Related products have been added."))
            return self.get(request, *args, **kwargs)

        if action == "remove":
            selected_ids = [k.split("-", 1)[1] for k in request.POST.keys() if k.startswith("product-")]
            product.related_products.remove(*selected_ids)
            product.save()
            product_changed.send(product)
            # For HTMX requests, don't show success message to avoid page disruption
            if not request.headers.get("HX-Request"):
                messages.success(self.request, _("Related products have been removed."))
            return self.get(request, *args, **kwargs)

        return self.get(request, *args, **kwargs)

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        from django.core.paginator import Paginator
        from django.db.models import Prefetch, Q

        ctx = super().get_context_data(**kwargs)
        product = self.get_product()

        # Handle both GET and POST parameters for HTMX compatibility
        request_data = (
            self.request.POST
            if self.request.method == "POST" and self.request.POST.get("keep-filters")
            else self.request.GET
        )

        filter_q = request_data.get("filter", "").strip()
        try:
            amount = int(request_data.get("amount", 25))
        except (TypeError, ValueError):
            amount = 25
        page_num = request_data.get("page", 1)

        related_qs = product.related_products.all().order_by("name")
        related_ids = list(related_qs.values_list("id", flat=True))

        filters = Q()
        if filter_q:
            matching_parent_ids = (
                Product.objects.filter(sub_type=PRODUCT_VARIANT)
                .filter(
                    Q(name__icontains=filter_q)
                    | Q(sku__icontains=filter_q)
                    | Q(parent__name__icontains=filter_q)
                    | Q(parent__sku__icontains=filter_q)
                )
                .values_list("parent_id", flat=True)
            )
            filters &= Q(name__icontains=filter_q) | Q(sku__icontains=filter_q) | Q(pk__in=matching_parent_ids)

        available_qs = (
            Product.objects.filter(filters)
            .exclude(sub_type=PRODUCT_VARIANT)
            .exclude(pk=product.pk)
            .exclude(pk__in=related_ids)
            .prefetch_related(
                Prefetch(
                    "variants",
                    queryset=Product.objects.exclude(pk__in=related_ids)
                    .exclude(pk=product.pk)
                    .order_by("variant_position", "pk"),
                    to_attr="available_variants",
                )
            )
            .order_by("name")
        )
        paginator = Paginator(available_qs, amount)
        available_page = paginator.get_page(page_num)

        ctx.update(
            {
                "related_products": related_qs,
                "filter": filter_q,
                "amount": amount,
                "page_sizes": [10, 25, 50, 100],
                "available_page": available_page,
                "available_paginator": paginator,
            }
        )
        return ctx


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
        (PROPERTY_VALUE_TYPE_DEFAULT, _("Default values"), configurables),
        (PROPERTY_VALUE_TYPE_FILTER, _("Filter values"), filterables),
        (PROPERTY_VALUE_TYPE_DISPLAY, _("Displayed values"), displayables),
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
            messages.error(request, _("Removing a property group must be confirmed. Nothing has been saved."))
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
        messages.success(request, _("Properties have been updated."))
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
        context = super().get_context_data(**kwargs)
        context["product"] = get_object_or_404(Product, pk=self.kwargs["id"])
        return context


class ProductDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes product with passed id."""

    model = Product
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = _("Product has been deleted.")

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
        messages.error(self.request, _("Invalid filter data."))
        if "id" in self.kwargs:
            url = reverse("lfs_manage_product_data", kwargs={"id": self.kwargs["id"]})
        else:
            url = reverse("lfs_manage_products_list")
        return HttpResponseRedirect(_url_with_search_query(self.request, url))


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

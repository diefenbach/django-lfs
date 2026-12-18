from typing import Dict, List, Tuple, Any, Optional
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views import View
from django.views.generic import UpdateView, CreateView, DeleteView, RedirectView, TemplateView

from lfs.caching.utils import lfs_get_object_or_404
from lfs.manage.mixins import DirectDeleteMixin, HtmxRedirectMixin
from lfs.manage.categories.forms import CategoryAddForm, CategoryDeleteForm, CategoryForm, CategoryViewForm
from lfs.manage.forms import seo_form
from lfs.manage.portlets.views import PortletsInlineView
from lfs.catalog.models import Category
from lfs.core.signals import category_changed
from lfs.manage.product_lists import offered_products, picked_products
from lfs.marketing import product_lists
from lfs.core.utils import set_category_levels
from lfs.manage import utils as manage_utils
from django.template.loader import render_to_string


class ManageCategoriesView(PermissionRequiredMixin, RedirectView):
    """Dispatches to the first top-level category of the sidebar or to the page without categories."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args: Any, **kwargs: Any) -> str:
        """Returns the data tab of the first top-level category, in the order of the sidebar, or the page that
        offers to add one when there are no categories."""
        category = Category.objects.filter(parent=None).order_by("position", "name").first()
        if category is None:
            return reverse("lfs_manage_no_categories")
        return reverse("lfs_manage_category", kwargs={"id": category.id})


class CategoryTabMixin:
    """Mixin for tab navigation in Category views."""

    template_name = "manage/categories/category.html"
    tab_name: Optional[str] = None

    def get_category(self) -> Category:
        """Gets the Category object."""
        return get_object_or_404(Category, pk=self.kwargs["id"])

    def get_categories_queryset(self):
        """Returns filtered Categories based on search parameter."""
        queryset = Category.objects.all().order_by("name")
        search_query = self.request.GET.get("q", "").strip()

        if search_query:
            queryset = queryset.filter(name__icontains=search_query)

        return queryset

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with tab navigation and Category."""
        ctx = super().get_context_data(**kwargs)
        category = getattr(self, "object", None) or self.get_category()

        ctx.update(
            {
                "category": category,
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(category),
                **self._get_navigation_context(category),
            }
        )
        return ctx

    def _get_tabs(self, category: Category) -> List[Tuple[str, str]]:
        """Creates tab navigation URLs with search parameter."""
        search_query = self.request.GET.get("q", "").strip()

        # Add search parameter if present
        if search_query:
            from urllib.parse import urlencode

            query_params = urlencode({"q": search_query})
        else:
            query_params = ""

        tabs = [
            ("data", reverse("lfs_manage_category", args=[category.pk]) + (f"?{query_params}" if query_params else "")),
            (
                "view",
                reverse("lfs_manage_category_view", args=[category.pk]) + (f"?{query_params}" if query_params else ""),
            ),
            (
                "products",
                reverse("lfs_manage_category_products", args=[category.pk])
                + (f"?{query_params}" if query_params else ""),
            ),
            (
                "seo",
                reverse("lfs_manage_category_seo", args=[category.pk]) + (f"?{query_params}" if query_params else ""),
            ),
            (
                "portlets",
                reverse("lfs_manage_category_portlets", args=[category.pk])
                + (f"?{query_params}" if query_params else ""),
            ),
        ]

        return tabs

    def _get_navigation_context(self, category: Category) -> Dict[str, Any]:
        """Returns navigation context data."""
        return {
            "category": category,
            "categories": self.get_categories_queryset(),
            "hierarchical_categories": self._build_hierarchical_categories(),
            # The sidebar opens collapsed except the way to the current category and its children.
            "open_category_ids": {category.id, *(parent.id for parent in category.get_parents())},
            "search_query": self.request.GET.get("q", ""),
        }

    def _build_hierarchical_categories(self):
        """Build a hierarchical list of categories for sortable sidebar."""
        search_query = self.request.GET.get("q", "").strip()

        # Get filtered categories based on search query
        filtered_categories = self.get_categories_queryset()

        # If no search query, show all categories in hierarchy
        if not search_query:

            def _add_category_with_children(category, level=0):
                """Recursively add category and its children with hierarchical structure."""
                # Create a category object with hierarchical data
                category_data = type(
                    "CategoryHierarchy",
                    (),
                    {"id": category.id, "name": category.name, "level": level, "category": category, "children": []},
                )()

                # Add children recursively - use direct database query instead of get_children()
                children = Category.objects.filter(parent=category).order_by("position", "name")
                for child in children:
                    child_data = _add_category_with_children(child, level + 1)
                    category_data.children.append(child_data)

                return category_data

            # Start with top-level categories (no parent)
            top_level_categories = Category.objects.filter(parent=None).order_by("position", "name")
            # Build hierarchical structure starting from top-level categories
            result = []
            for category in top_level_categories:
                result.append(_add_category_with_children(category))
        else:
            # For search results, show only matching categories in a flat structure
            # but maintain parent-child relationships where both match
            result = []
            for category in filtered_categories:
                # Create a category object with hierarchical data
                category_data = type(
                    "CategoryHierarchy",
                    (),
                    {
                        "id": category.id,
                        "name": category.name,
                        "level": category.level,
                        "category": category,
                        "children": [],
                    },
                )()
                result.append(category_data)

        return result


class CategoryDataView(PermissionRequiredMixin, CategoryTabMixin, UpdateView):
    """View for data tab of a Category."""

    model = Category
    form_class = CategoryForm
    tab_name = "data"
    help_anchor = "categories-management-data"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the data tab after successful save."""
        return reverse("lfs_manage_category", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        # Handle image deletion if checkbox is checked
        if self.request.POST.get("delete_image"):
            # Delete the stored file and clear it on the form's instance, which the form saves below; clearing it
            # on a fresh copy only would let the form save the old file name back.
            stored = self.get_object().image
            if stored:
                stored.delete(save=False)
            form.instance.image = None

        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "Category data has been saved."))
        return response


class CategoryViewView(PermissionRequiredMixin, CategoryTabMixin, UpdateView):
    """View for view tab of a Category."""

    model = Category
    form_class = CategoryViewForm
    tab_name = "view"
    help_anchor = "categories-management-view"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the view tab after successful save."""
        return reverse("lfs_manage_category_view", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "View data has been saved."))
        return response


class CategoryProductsView(PermissionRequiredMixin, CategoryTabMixin, TemplateView):
    """Products tab of a category: the products offered on the left, the products of the category on the right, moved
    by drag and drop (product-lists.js) and saved at once with the save pill.

    Both lists load page by page, so the save pill's form sends only the changes: the ids of the products added as
    "add" and of those removed as "remove"; the products of the category that are not sent stay. Unknown or repeated
    products, a product both added and removed and invalid values are refused with 400 and nothing is stored. Saving
    sends ``category_changed``, which clears the shop's caches."""

    tab_name = "products"
    help_anchor = "categories-management-products"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Add and remove the products sent, then redirect to the tab with its products filter."""
        category = self.get_category()
        try:
            added = product_lists.parse_ids(request.POST.getlist("add"))
            removed = product_lists.parse_ids(request.POST.getlist("remove"))
            product_lists.change_set(category.products, added, removed)
        except product_lists.InvalidIds as error:
            return HttpResponseBadRequest(str(error))
        category_changed.send(category)
        messages.success(request, pgettext_lazy("manage", "The products of the category have been saved."))
        query = {"keep-filters": "1"}
        if request.GET.get("q"):
            query["q"] = request.GET["q"]
        url = reverse("lfs_manage_category_products", kwargs={"id": category.pk})
        return HttpResponseRedirect(f"{url}?{urlencode(query)}")

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """A page of the category's products, the products offered with the filters of the request, and what the
        picked list shows."""
        ctx = super().get_context_data(**kwargs)
        category = ctx["category"]
        picked = picked_products(self.request, category.products.all())
        offered = offered_products(self.request, "products", category.products.values_list("pk", flat=True))
        product_lists.add_variant_options(picked["listed"] + list(offered["page"] or []))
        ctx.update(offered)
        ctx.update(picked)
        ctx.update(
            {
                "title": pgettext_lazy("manage", "Products of this category"),
                "icon": "bi-check-circle",
                "help": pgettext_lazy(
                    "manage", "The products shown in this category. The shop sorts them, so they are not sorted here."
                ),
                "unordered": True,
                "changes": True,
            }
        )
        return ctx


class CategorySEOView(PermissionRequiredMixin, CategoryTabMixin, UpdateView):
    """View for SEO tab of a Category."""

    model = Category
    form_class = seo_form(Category)
    tab_name = "seo"
    help_anchor = "categories-management-seo"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the SEO tab after successful save."""
        return reverse("lfs_manage_category_seo", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "SEO data has been saved."))
        return response


class CategoryPortletsView(PermissionRequiredMixin, CategoryTabMixin, TemplateView):
    """View for portlets tab of a Category."""

    tab_name = "portlets"
    help_anchor = "categories-management-portlets"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with portlets."""
        ctx = super().get_context_data(**kwargs)
        category = self.get_category()
        ctx["portlets"] = PortletsInlineView().get(self.request, category)
        return ctx


class CategoryCreateView(HtmxRedirectMixin, SuccessMessageMixin, PermissionRequiredMixin, CreateView):
    """Provides a form to add a new category."""

    model = Category
    form_class = CategoryAddForm
    template_name = "manage/categories/add_category.html"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Category has been added.")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["parent_id"] = self.kwargs.get("parent_id")
        try:
            parent_category = Category.objects.get(pk=self.kwargs.get("parent_id"))
        except Category.DoesNotExist:
            context["parent_name"] = ""
        else:
            context["parent_name"] = parent_category.name
        return context

    def get_success_url(self):
        return reverse("lfs_manage_category", kwargs={"id": self.object.id})

    def form_valid(self, form):
        """Saves the category with proper parent and position."""
        category = form.save(commit=False)

        # Set parent if provided
        parent_id = self.kwargs.get("parent_id")
        if parent_id:
            parent = get_object_or_404(Category, pk=parent_id)
            category.parent = parent
            category.level = parent.level + 1
        else:
            category.parent = None
            # Top-level categories are level 1, as in set_category_levels and the category tree.
            category.level = 1

        category.position = 999
        category.save()

        # Update positions
        from lfs.manage import utils as manage_utils

        manage_utils.update_category_positions(category.parent)

        return super().form_valid(form)


class CategoryDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a category."""

    template_name = "manage/categories/delete_category.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """Adds the category, its direct subcategories and the number of all its subcategories, nested ones
        included, which the choice of the dialog names."""
        context = super().get_context_data(**kwargs)
        category = get_object_or_404(Category, pk=self.kwargs["id"])
        context["category"] = category
        context["subcategories"] = list(category.category_set.order_by("position"))
        context["all_subcategories_count"] = len(_subcategory_ids(category))
        return context


class CategoryDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes category with passed id."""

    model = Category
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Category has been deleted.")

    form_class = CategoryDeleteForm

    def get_success_url(self):
        return reverse("lfs_manage_categories")

    def form_valid(self, form: CategoryDeleteForm) -> HttpResponse:
        """Deletes the category and, as the manager chose, moves its subcategories up one level, into its place
        among its siblings, or deletes them with it. Positions and levels are set again afterwards. Products are
        never deleted; they only lose their assignments to the deleted categories."""
        category = self.object
        parent = category.parent

        if form.cleaned_data["subcategories"] == CategoryDeleteForm.DELETE:
            Category.objects.filter(pk__in=_subcategory_ids(category)).delete()
            response = super().form_valid(form)
            manage_utils.update_category_positions(parent)
            return response

        siblings = list(Category.objects.filter(parent=parent).order_by("position"))
        index = siblings.index(category)
        children = list(category.category_set.order_by("position"))
        for position, sibling in enumerate(siblings[:index] + children + siblings[index + 1 :]):
            sibling.parent = parent
            sibling.position = position
            sibling.save()
        response = super().form_valid(form)
        manage_utils.update_category_positions(parent)
        if children:
            set_category_levels()
        return response

    def form_invalid(self, form: CategoryDeleteForm) -> HttpResponse:
        """Rejects an unknown choice for the subcategories without deleting anything. The dialog posts only valid
        values, so this answers only forged or broken requests."""
        return HttpResponseBadRequest("Invalid choice for the subcategories.")


def _subcategory_ids(category: Category) -> List[int]:
    """Return the ids of all subcategories of ``category``, nested ones included, read from the database (not from
    the cache of ``Category.get_all_children``)."""
    ids: List[int] = []
    level = [category.pk]
    while level:
        level = list(Category.objects.filter(parent__in=level).values_list("pk", flat=True))
        ids.extend(level)
    return ids


class CategoryViewByIDView(PermissionRequiredMixin, RedirectView):
    """Displays category with passed id."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        category_id = self.kwargs["id"]
        category = lfs_get_object_or_404(Category, pk=category_id)
        return reverse("lfs_category", kwargs={"slug": category.slug})


class NoCategoriesView(PermissionRequiredMixin, TemplateView):
    """Displays that there are no categories."""

    template_name = "manage/categories/no_categories.html"
    permission_required = "core.manage_shop"


def category_view(request, category_id):
    """Renders the view tab content for a category."""
    category = lfs_get_object_or_404(Category, pk=category_id)
    form = CategoryViewForm(instance=category)

    return render_to_string(
        "manage/categories/tabs/_view.html",
        request=request,
        context={
            "category": category,
            "form": form,
        },
    )


class SortCategoriesView(PermissionRequiredMixin, View):
    """Stores the order and the parents of the categories after drag & drop in the sidebar."""

    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Stores the posted tree and answers with the success message (manage/snippets/messages.html), which the
        page shows; 400 without a tree. Malformed data raises, so it is logged instead of reported as success."""
        categories_data = request.POST.get("categories", "")
        if not categories_data:
            return HttpResponseBadRequest("No category data received.")

        # Parse the hierarchical category data, format: category[123]=parent_id&...
        categories_by_parent: Dict[str, List[str]] = {}
        for pair in categories_data.split("&"):
            if "=" in pair:
                child_part, parent_id = pair.split("=", 1)
                if child_part.startswith("category[") and child_part.endswith("]"):
                    categories_by_parent.setdefault(parent_id, []).append(child_part[9:-1])

        # Update categories with proper positioning
        for parent_id, child_ids in categories_by_parent.items():
            pos = 10
            for child_id in child_ids:
                try:
                    child_obj = Category.objects.get(pk=child_id)
                    parent_obj = None if parent_id == "root" else Category.objects.get(pk=parent_id)
                except Category.DoesNotExist:
                    continue
                child_obj.parent = parent_obj
                child_obj.position = pos
                child_obj.save()
                pos += 10

        # Update category levels after all changes
        set_category_levels()

        messages.success(request, pgettext_lazy("manage", "The categories have been sorted."))
        return render(request, "manage/snippets/messages.html")

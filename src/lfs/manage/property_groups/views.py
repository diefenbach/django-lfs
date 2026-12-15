import json
from urllib.parse import urlencode
from typing import Dict, List, Literal, Tuple, Any, Optional

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.auth.decorators import permission_required
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce
from django.core.paginator import EmptyPage, Page, Paginator
from django.db import transaction
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views.generic import UpdateView, CreateView, DeleteView, RedirectView, TemplateView

from lfs.catalog.settings import PROPERTY_FIELD_CHOICES
from lfs.catalog.models import GroupsPropertiesRelation, Product, Property, PropertyGroup
from lfs.core.utils import LazyEncoder
from lfs.core.signals import product_removed_property_group
from lfs.manage.product_lists import PAGE_SIZE, offered_products, picked_products
from lfs.manage.mixins import BackToProductMixin, DirectDeleteMixin, HtmxRedirectMixin
from lfs.manage.property_groups.forms import PropertyGroupForm
from lfs.marketing import product_lists

# The filters of the group list beside the property group pages, by the value of its ``show`` parameter.
PROPERTY_GROUP_FILTERS: Dict[str, Q] = {
    "without_products": Q(product_count=0),
    "without_properties": Q(property_count=0),
}


def _count_of(rows: QuerySet, group_field: str) -> Coalesce:
    """Return an expression that counts the ``rows`` of a group, as a subquery: ``rows`` link to the group through
    ``group_field``, which matches the outer group by ``OuterRef``.

    Subqueries keep the two counts of a group apart; two joins would multiply its products by its properties."""
    rows = rows.filter(**{group_field: OuterRef("pk")}).order_by().values(group_field)
    return Coalesce(Subquery(rows.annotate(n=Count("pk")).values("n")), 0)


class ManagePropertyGroupsView(PermissionRequiredMixin, RedirectView):
    """Dispatches to the first property group or to the add property group form."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        # Use the same filtering logic as the tab mixin
        queryset = PropertyGroup.objects.all().order_by("name")
        search_query = self.request.GET.get("q", "").strip()

        if search_query:
            queryset = queryset.filter(name__icontains=search_query)

        try:
            property_group = queryset[0]
            return reverse("lfs_manage_property_group", kwargs={"id": property_group.id})
        except IndexError:
            return reverse("lfs_manage_no_property_groups")


class PropertyGroupTabMixin(BackToProductMixin):
    """Mixin for tab navigation in PropertyGroup views, with the way back to the product the manager came from (see
    ``BackToProductMixin``)."""

    template_name = "manage/property_groups/property_group.html"
    tab_name: Optional[str] = None

    def get_property_group(self) -> PropertyGroup:
        """Gets the PropertyGroup object."""
        return get_object_or_404(PropertyGroup, pk=self.kwargs["id"])

    def get_property_groups_queryset(self) -> "QuerySet[PropertyGroup]":
        """Return the groups of the sidebar by name, matching the search query (``q``, in the name) and the filter
        (``show``, see ``PROPERTY_GROUP_FILTERS``; an unknown one is ignored), each with the numbers of its
        properties (``property_count``) and products (``product_count``)."""
        queryset = PropertyGroup.objects.annotate(
            property_count=_count_of(GroupsPropertiesRelation.objects.all(), "group"),
            product_count=_count_of(PropertyGroup.products.through.objects.all(), "propertygroup"),
        )
        search_query = self.request.GET.get("q", "").strip()
        if search_query:
            queryset = queryset.filter(name__icontains=search_query)
        lookup = PROPERTY_GROUP_FILTERS.get(self.request.GET.get("show", ""))
        if lookup is not None:
            queryset = queryset.filter(lookup)
        return queryset.order_by("name", "pk")

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with tab navigation and PropertyGroup."""
        # Ensure object is set before calling super()
        if not hasattr(self, "object") or self.object is None:
            self.object = self.get_property_group()

        ctx = super().get_context_data(**kwargs)
        property_group = self.object

        ctx.update(
            {
                "property_group": property_group,
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(property_group),
                "back_to_product": self.back_to_product,
                "next_query": self.with_next(""),
                **self._get_navigation_context(property_group),
            }
        )
        return ctx

    def form_action(self) -> str:
        """The URL a tab's form posts to: the tab's, keeping the sidebar's search and filter and ``next``."""
        return self.with_next(self.request.path + self._list_query())

    def saved_tab_url(self, url_name: str, property_group: PropertyGroup) -> str:
        """The URL of a tab after saving it: it keeps the filters of its lists, the sidebar's search and filter and
        ``next``."""
        url = reverse(url_name, kwargs={"id": property_group.pk}) + self._list_query()
        return self.with_next(url + ("&" if "?" in url else "?") + "keep-filters=1")

    def _list_query(self) -> str:
        """Return the query string (with ``?``) that keeps the search and the filter of the sidebar, or ``""``."""
        params = {key: self.request.GET.get(key, "").strip() for key in ("q", "show")}
        params = {key: value for key, value in params.items() if value}
        return "?" + urlencode(params) if params else ""

    def _get_tabs(self, property_group: PropertyGroup) -> List[Tuple[str, str]]:
        """Returns the key and URL of each tab, keeping the search and the filter of the sidebar and ``next``."""
        suffix = self._list_query()
        return [
            (key, self.with_next(reverse(url_name, args=[property_group.pk]) + suffix))
            for key, url_name in [
                ("data", "lfs_manage_property_group"),
                ("products", "lfs_manage_property_group_products"),
                ("properties", "lfs_manage_property_group_properties"),
            ]
        ]

    def _get_navigation_context(self, property_group: PropertyGroup) -> Dict[str, Any]:
        """Return the sidebar's groups, its search, its filter and the query string its links keep."""
        return {
            "property_group": property_group,
            "property_groups": self.get_property_groups_queryset(),
            "search_query": self.request.GET.get("q", ""),
            "show": self.request.GET.get("show", ""),
            "list_query": self._list_query(),
        }


class PropertyGroupDataView(PermissionRequiredMixin, PropertyGroupTabMixin, UpdateView):
    """View for data tab of a PropertyGroup."""

    model = PropertyGroup
    form_class = PropertyGroupForm
    tab_name = "data"
    help_anchor = "property-groups-management-data"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_object(self, queryset=None):
        """Get the PropertyGroup object."""
        return self.get_property_group()

    def get_success_url(self) -> str:
        """Stays on the data tab after successful save, keeping ``next``."""
        return self.with_next(reverse("lfs_manage_property_group", kwargs={"id": self.object.pk}))

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "Property group has been saved."))
        return response


class PropertyGroupProductsView(PermissionRequiredMixin, PropertyGroupTabMixin, TemplateView):
    """Products tab of a property group: the products offered on the left, the products of the group on the right,
    moved by drag and drop (product-lists.js) and saved at once with the save pill.

    Both lists load page by page, so the save pill's form sends only the changes: the ids of the products added as
    "add" and of those removed as "remove". Removing a product deletes its values for the group's properties
    (listener of ``product_removed_property_group``), so it needs "confirmed", which the save pill sends after asking
    in a modal (PropertyGroupRemoveConfirmView). Invalid ids and unconfirmed removals are refused with 400 and
    nothing is stored."""

    tab_name = "products"
    help_anchor = "property-groups-management-products"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Add and remove the products sent, then redirect to the tab."""
        property_group = self.get_property_group()
        try:
            added = product_lists.parse_ids(request.POST.getlist("add"))
            removed = product_lists.parse_ids(request.POST.getlist("remove"))
            if removed and not request.POST.get("confirmed"):
                raise product_lists.InvalidIds("Removing products must be confirmed")
            with transaction.atomic():
                product_lists.change_set(property_group.products, added, removed)
                for product in Product.objects.filter(pk__in=removed):
                    product_removed_property_group.send(sender=property_group, product=product)
        except product_lists.InvalidIds as error:
            return HttpResponseBadRequest(str(error))
        messages.success(request, pgettext_lazy("manage", "The products of the property group have been saved."))
        return HttpResponseRedirect(self.saved_tab_url("lfs_manage_property_group_products", property_group))

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """A page of the group's products, the products offered with the filters of the request, and what the picked
        list shows."""
        ctx = super().get_context_data(**kwargs)
        property_group = ctx["property_group"]
        picked = picked_products(self.request, property_group.products.all())
        offered = offered_products(
            self.request, "property_group_products", property_group.products.values_list("pk", flat=True)
        )
        product_lists.add_variant_options(picked["listed"] + list(offered["page"] or []))
        ctx.update(offered)
        ctx.update(picked)
        ctx.update(
            {
                "title": pgettext_lazy("manage", "Products of this property group"),
                "icon": "bi-check-circle",
                "unordered": True,
                "changes": True,
                "form_action": self.form_action(),
            }
        )
        return ctx


class PropertyGroupPropertiesView(PermissionRequiredMixin, PropertyGroupTabMixin, TemplateView):
    """Properties tab of a property group: the properties offered on the left, the group's properties in their order
    on the right, moved and sorted by drag and drop (product-lists.js) and saved at once with the save pill.

    The save pill's form sends the group's properties in their order ("properties"). Removing a property deletes the
    products' values for it in this group (listener of the relation's ``pre_delete``), so it needs "confirmed", which
    the save pill sends after asking in a modal (PropertyGroupRemoveConfirmView). Unknown, local or repeated
    properties and unconfirmed removals are refused with 400 and nothing is stored."""

    tab_name = "properties"
    help_anchor = "property-groups-management-properties"
    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Store the properties sent in their order, then redirect to the tab."""
        property_group = self.get_property_group()
        try:
            ids = product_lists.parse_ids(request.POST.getlist("properties"))
            _save_properties(property_group, ids, bool(request.POST.get("confirmed")))
        except product_lists.InvalidIds as error:
            return HttpResponseBadRequest(str(error))
        messages.success(request, pgettext_lazy("manage", "The properties of the property group have been saved."))
        return HttpResponseRedirect(self.saved_tab_url("lfs_manage_property_group_properties", property_group))

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """The group's properties in their order and a page of the properties offered, filtered by the search
        ("filter") and the type ("properties_type_filter"), which a request with "page" or "keep-filters" takes from
        the session when it does not send them."""
        ctx = super().get_context_data(**kwargs)
        property_group = ctx["property_group"]
        data, session = self.request.GET, self.request.session
        keep = data.get("keep-filters") or data.get("page")
        search = data.get("filter", session.get("property_group_properties_filter", "") if keep else "")
        type_filter = data.get(
            "properties_type_filter", session.get("property_group_properties_type", "All") if keep else "All"
        )
        session["property_group_properties_filter"] = search
        session["property_group_properties_type"] = type_filter

        listed = [gp.property for gp in property_group.groupproperties.select_related("property")]
        offered = Property.objects.exclude(local=True).exclude(pk__in=[p.pk for p in listed])
        if search:
            offered = offered.filter(name__icontains=search)
        if type_filter in {str(value) for value, label in PROPERTY_FIELD_CHOICES}:
            offered = offered.filter(type=type_filter)
        paginator = Paginator(offered.order_by("name", "id"), PAGE_SIZE)
        try:
            page: Page | Literal[0] = paginator.page(data.get("page", 1))
        except EmptyPage:
            page = 0
        ctx.update(
            {
                "listed": listed,
                "page": page,
                "filter": search,
                "type_filter": type_filter,
                "type_choices": PROPERTY_FIELD_CHOICES,
                "form_action": self.form_action(),
            }
        )
        return ctx


@transaction.atomic
def _save_properties(property_group: PropertyGroup, property_ids: List[int], confirmed: bool) -> None:
    """Make the group hold exactly the given properties in this order (positions 10, 20, ...). Raises ``InvalidIds``
    without changing anything for an unknown or local property, or when a property is removed without ``confirmed``
    (removing deletes the products' values for it in this group)."""
    known = set(Property.objects.filter(pk__in=property_ids, local=False).values_list("pk", flat=True))
    unknown = [i for i in property_ids if i not in known]
    if unknown:
        raise product_lists.InvalidIds(f"Unknown properties: {unknown}")
    stored = {gp.property_id: gp for gp in GroupsPropertiesRelation.objects.filter(group=property_group)}
    removed = [gp for property_id, gp in stored.items() if property_id not in property_ids]
    if removed and not confirmed:
        raise product_lists.InvalidIds("Removing properties must be confirmed")
    for gp in removed:
        gp.delete()
    for index, property_id in enumerate(property_ids):
        gp = stored.get(property_id) or GroupsPropertiesRelation(group=property_group, property_id=property_id)
        gp.position = (index + 1) * 10
        gp.save()


class PropertyGroupRemoveConfirmView(PermissionRequiredMixin, TemplateView):
    """Asks in the large modal to confirm saving the Products or the Properties tab of a property group while it
    removes products (``product``) or properties (``property``) of the group. For a property it names how many
    products lose their value for it; for a product whether it loses values (the list turns into one line with the
    numbers above ``MANY_PRODUCTS`` products). The confirming button submits the tab's form with ``confirmed``."""

    MANY_PRODUCTS = 10

    template_name = "manage/property_groups/remove_confirm.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """The group, the mode ("products" or "properties") and the removed rows, each with its number."""
        ctx = super().get_context_data(**kwargs)
        property_group = get_object_or_404(PropertyGroup, pk=self.kwargs["id"])
        products = [i for i in self.request.GET.getlist("product") if i.isdigit()]
        properties = [i for i in self.request.GET.getlist("property") if i.isdigit()]
        in_group = Q(property_values__property_group=property_group)
        if products:
            items = [
                (product.get_name(), product.value_count)
                for product in property_group.products.filter(pk__in=products)
                .annotate(value_count=Count("property_values", filter=in_group))
                .order_by("name")
            ]
            ctx.update(
                {
                    "mode": "products",
                    "many": len(items) > self.MANY_PRODUCTS,
                    "with_values": sum(1 for name, count in items if count),
                }
            )
        else:
            items = [
                (prop.name, prop.product_count)
                for prop in property_group.properties.filter(pk__in=properties)
                .annotate(product_count=Count("property_values__product", distinct=True, filter=in_group))
                .order_by("name")
            ]
            ctx["mode"] = "properties"
        ctx.update({"name": property_group.name, "items": items})
        return ctx


class NoPropertyGroupsView(PermissionRequiredMixin, TemplateView):
    """Displays that there are no property groups."""

    template_name = "manage/property_groups/no_property_groups.html"
    permission_required = "core.manage_shop"


class PropertyGroupCreateView(HtmxRedirectMixin, SuccessMessageMixin, PermissionRequiredMixin, CreateView):
    """Provides a form to add a new property group."""

    model = PropertyGroup
    form_class = PropertyGroupForm
    template_name = "manage/property_groups/add_property_group.html"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Property group has been created.")

    def get_success_url(self):
        return reverse("lfs_manage_property_group", kwargs={"id": self.object.id})

    def get_context_data(self, **kwargs):
        # CreateView doesn't need object set, but ensure it's None for consistency
        if not hasattr(self, "object"):
            self.object = None

        context = super().get_context_data(**kwargs)
        context["property_groups"] = PropertyGroup.objects.all()
        context["came_from"] = self.request.GET.get("came_from", reverse("lfs_manage_property_groups"))
        return context


class PropertyGroupDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a property group."""

    template_name = "manage/property_groups/delete_property_group.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["property_group"] = get_object_or_404(PropertyGroup, pk=self.kwargs["id"])
        return context


class PropertyGroupDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes property group with passed id."""

    model = PropertyGroup
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Property group has been deleted.")

    def get_success_url(self):
        return reverse("lfs_manage_property_groups")


@permission_required("core.manage_shop")
def sort_property_groups(request):
    """Sort property groups"""
    property_group_list = request.POST.get("serialized", "").split("&")
    if len(property_group_list) > 0:
        pos = 10
        for cat_str in property_group_list:
            elem, pg_id = cat_str.split("=")
            pg = PropertyGroup.objects.get(pk=pg_id)
            pg.position = pos
            pg.save()
            pos += 10

    result = json.dumps(
        {
            "message": pgettext_lazy("manage", "The Property groups have been sorted."),
        },
        cls=LazyEncoder,
    )

    return HttpResponse(result, content_type="application/json")

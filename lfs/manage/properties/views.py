from typing import Dict, Any, List, Optional, Tuple
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db import transaction
from django.db.models import Count, Max, Prefetch, Q, QuerySet
from django.forms import Form
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import UpdateView, CreateView, DeleteView, RedirectView, TemplateView, View

from lfs.caching.listeners import invalidate_cache_group_id
from lfs.catalog.models import GroupsPropertiesRelation, Product, Property, PropertyGroup, PropertyOption
from lfs.catalog.settings import PROPERTY_NUMBER_FIELD, PROPERTY_SELECT_FIELD, PROPERTY_TEXT_FIELD
from lfs.core.signals import property_type_changed
from lfs.core.utils import atof
from lfs.manage.load_on_scroll import LoadOnScrollMixin, get_page
from lfs.manage.mixins import BackToProductMixin, DirectDeleteMixin, HtmxRedirectMixin
from lfs.manage.properties.forms import PropertyAddForm, PropertyDataForm
from lfs.marketing import product_lists

# The filters of the property list beside the property pages, by the value of its ``show`` parameter.
PROPERTY_FILTERS: Dict[str, Q] = {
    "variants": Q(variants=True),
    "filterable": Q(filterable=True),
    "configurable": Q(configurable=True),
    "display_on_product": Q(display_on_product=True),
    "text": Q(type=PROPERTY_TEXT_FIELD),
    "number": Q(type=PROPERTY_NUMBER_FIELD),
    "select": Q(type=PROPERTY_SELECT_FIELD),
    "without_products": Q(product_count=0),
}


class ManagePropertiesView(PermissionRequiredMixin, RedirectView):
    """Dispatches to the first global property or, without one, to the page that says there are none."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args: Any, **kwargs: Any) -> str:
        """Return the first global property's page, or the empty page that offers to add one."""
        property = Property.objects.filter(local=False).first()
        if property is None:
            return reverse("lfs_manage_no_properties")
        return reverse("lfs_manage_property", kwargs={"id": property.id})


class PropertyNavigationMixin(BackToProductMixin):
    """Mixin for navigation in Property views: the sidebar with the properties and the tabs of the property, and the
    way back to the product the manager came from (see ``BackToProductMixin``)."""

    template_name = "manage/properties/property.html"
    tab_name: Optional[str] = None

    def get_property(self) -> Property:
        """Gets the Property object."""
        return get_object_or_404(Property, pk=self.kwargs["id"])

    def get_properties_queryset(self) -> "QuerySet[Property]":
        """Return the global properties of the sidebar by name, matching the search query (``q``, in name or title)
        and the filter (``show``, see ``PROPERTY_FILTERS``; an unknown one is ignored), each with the number of
        groups it is in (``group_count``) and of the products that have it through these groups, each counted once
        (``product_count``)."""
        queryset = Property.objects.filter(local=False).annotate(
            group_count=Count("groups", distinct=True),
            product_count=Count("groups__products", distinct=True),
        )
        search_query = self.request.GET.get("q", "").strip()
        if search_query:
            queryset = queryset.filter(Q(name__icontains=search_query) | Q(title__icontains=search_query))
        lookup = PROPERTY_FILTERS.get(self.request.GET.get("show", ""))
        if lookup is not None:
            queryset = queryset.filter(lookup)
        return queryset.order_by("name", "pk")

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with navigation and Property."""
        ctx = super().get_context_data(**kwargs)
        property = getattr(self, "object", None) or self.get_property()

        ctx.update(
            {
                "property": property,
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(property),
                "back_to_product": self.back_to_product,
                "next_query": self.with_next(""),
                **self._get_navigation_context(property),
            }
        )
        return ctx

    def _list_query(self) -> str:
        """Return the query string (with ``?``) that keeps the search and the filter of the sidebar, or ``""``."""
        params = {key: self.request.GET.get(key, "").strip() for key in ("q", "show")}
        params = {key: value for key, value in params.items() if value}
        return "?" + urlencode(params) if params else ""

    def _get_tabs(self, property: Property) -> List[Tuple[str, str]]:
        """Returns the key and URL of each tab, keeping the search and the filter of the sidebar and ``next``."""
        suffix = self._list_query()
        return [
            (
                key,
                self.with_next(reverse(url_name, kwargs={"id": property.pk}) + suffix),
            )
            for key, url_name in [
                ("data", "lfs_manage_property"),
                ("property_groups", "lfs_manage_property_property_groups"),
                ("products", "lfs_manage_property_products"),
            ]
        ]

    def _get_navigation_context(self, property: Property) -> Dict[str, Any]:
        """Return the sidebar's properties, its search, its filter and the query string its links keep."""
        return {
            "property": property,
            "properties": self.get_properties_queryset(),
            "search_query": self.request.GET.get("q", ""),
            "show": self.request.GET.get("show", ""),
            "list_query": self._list_query(),
        }


class PropertyDataView(PermissionRequiredMixin, PropertyNavigationMixin, UpdateView):
    """View for data tab of a Property."""

    model = Property
    form_class = PropertyDataForm
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    tab_name = "data"
    help_anchor = "properties-management-data"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Adds the field types whose settings the page shows when they are chosen in the form."""
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            {
                "select_field_type": PROPERTY_SELECT_FIELD,
                "number_field_type": PROPERTY_NUMBER_FIELD,
            }
        )
        return ctx

    def get_success_url(self) -> str:
        """Stays on the data tab after successful save, keeping ``next``."""
        return self.with_next(reverse("lfs_manage_property", kwargs={"id": self.object.pk}))

    def form_valid(self, form):
        """Saves and shows success message."""
        old_type = self.get_object().type
        response = super().form_valid(form)

        # Send signal only when the type changed as all values are deleted.
        if old_type != self.object.type:
            property_type_changed.send(self.object)

        # invalidate global properties version number (all product property caches will be invalidated)
        invalidate_cache_group_id("global-properties-version")

        self._update_property_positions()
        messages.success(self.request, _("Property has been saved."))
        return response

    def _update_property_positions(self):
        """Updates position of properties."""
        for i, property in enumerate(Property.objects.exclude(local=True)):
            property.position = (i + 1) * 10
            property.save()


class PropertyCreateView(HtmxRedirectMixin, SuccessMessageMixin, PermissionRequiredMixin, CreateView):
    """Provides a form to add a new property."""

    model = Property
    form_class = PropertyAddForm
    template_name = "manage/properties/add_property.html"
    permission_required = "core.manage_shop"
    success_message = _("Property has been created.")

    def get_success_url(self):
        return reverse("lfs_manage_property", kwargs={"id": self.object.id})

    def form_valid(self, form):
        """Saves the property with default values."""
        response = super().form_valid(form)
        self.object.position = 1000
        self.object.title = self.object.name
        self.object.save()
        self._update_property_positions()
        return response

    def _update_property_positions(self):
        """Updates position of properties."""
        for i, property in enumerate(Property.objects.exclude(local=True)):
            property.position = (i + 1) * 10
            property.save()


class PropertyDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a property."""

    template_name = "manage/properties/delete_property.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["property"] = get_object_or_404(Property, pk=self.kwargs["id"])
        return context


class PropertyDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes property with passed id."""

    model = Property
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = _("Property has been deleted.")

    def get_success_url(self):
        return reverse("lfs_manage_properties")

    def form_valid(self, form: Form) -> HttpResponse:
        """Deletes the property, renumbers the others and invalidates the property caches."""
        response = super().form_valid(form)
        self._update_property_positions()
        # invalidate global properties version number (all product property caches will be invalidated)
        invalidate_cache_group_id("global-properties-version")
        return response

    def _update_property_positions(self):
        """Updates position of properties."""
        for i, property in enumerate(Property.objects.exclude(local=True)):
            property.position = (i + 1) * 10
            property.save()


class NoPropertiesView(PermissionRequiredMixin, TemplateView):
    """Displays that no properties exist."""

    template_name = "manage/properties/no_properties.html"
    permission_required = "core.manage_shop"


class PropertyOptionAddView(PermissionRequiredMixin, BackToProductMixin, RedirectView):
    """Adds option to property with passed property id, then returns to the property's page, keeping ``next``."""

    permission_required = "core.manage_shop"

    def post(self, request, *args, **kwargs):
        property = get_object_or_404(Property, pk=kwargs["property_id"])

        name = request.POST.get("name", "").strip()
        price_str = request.POST.get("price", "")

        if name:
            try:
                price = abs(atof(str(price_str))) if price_str else 0.0
            except (TypeError, ValueError):
                price = 0.0

            PropertyOption.objects.create(name=name, price=price, property=property)

            # invalidate global properties version number (all product property caches will be invalidated)
            invalidate_cache_group_id("global-properties-version")

            messages.success(request, _("Option has been added."))
        else:
            messages.error(request, _("Option could not be added. Name is required."))

        return super().post(request, *args, **kwargs)

    def get_redirect_url(self, *args: Any, **kwargs: Any) -> str:
        """Return the property's page, keeping ``next``."""
        return self.with_next(reverse("lfs_manage_property", kwargs={"id": kwargs["property_id"]}))

    def _update_positions(self, property):
        """Updates position of options of given property."""
        for i, option in enumerate(property.options.all()):
            option.position = (i + 1) * 10
            option.save()


class PropertyOptionUpdateView(PermissionRequiredMixin, BackToProductMixin, RedirectView):
    """Updates option of property with passed property id, then returns to the property's page, keeping ``next``."""

    permission_required = "core.manage_shop"

    def post(self, request, *args, **kwargs):
        property = get_object_or_404(Property, pk=kwargs["property_id"])
        option_id = request.POST.get("option_id")

        try:
            option = PropertyOption.objects.get(pk=option_id, property=property)
        except PropertyOption.DoesNotExist:
            messages.error(request, _("Option not found."))
        else:
            name = request.POST.get("name", "").strip()
            price_str = request.POST.get("price", "")

            if name:
                try:
                    price = abs(atof(str(price_str))) if price_str else 0.0
                except (TypeError, ValueError):
                    price = 0.0

                option.name = name
                option.price = price
                option.save()

                # invalidate global properties version number (all product property caches will be invalidated)
                invalidate_cache_group_id("global-properties-version")

                messages.success(request, _("Option has been updated."))
            else:
                messages.error(request, _("Option could not be updated. Name is required."))

        return super().post(request, *args, **kwargs)

    def get_redirect_url(self, *args: Any, **kwargs: Any) -> str:
        """Return the property's page, keeping ``next``."""
        return self.with_next(reverse("lfs_manage_property", kwargs={"id": kwargs["property_id"]}))

    def _update_positions(self, property):
        """Updates position of options of given property."""
        for i, option in enumerate(property.options.all()):
            option.position = (i + 1) * 10
            option.save()


class PropertyOptionDeleteView(PermissionRequiredMixin, View):
    """Deletes the option with the given id, renumbers the remaining options and invalidates the property caches.

    Only DELETE: the property page sends it with htmx and replaces the option's row with the empty response.
    """

    http_method_names = ["delete"]
    permission_required = "core.manage_shop"

    def delete(self, request: HttpRequest, option_id: int) -> HttpResponse:
        """Deletes the option and returns an empty response that removes its row."""
        option = get_object_or_404(PropertyOption, pk=option_id)
        property = option.property
        option.delete()
        self._update_positions(property)
        # invalidate global properties version number (all product property caches will be invalidated)
        invalidate_cache_group_id("global-properties-version")
        return HttpResponse()

    def _update_positions(self, property):
        """Updates position of options of given property."""
        for i, option in enumerate(property.options.all()):
            option.position = (i + 1) * 10
            option.save()


class PropertyGroupsView(PermissionRequiredMixin, PropertyNavigationMixin, TemplateView):
    """Property groups tab of a property: the groups offered on the left (found by a search, ``filter``), the
    property's groups on the right, moved by drag and drop (product-lists.js) and saved at once with the save pill.

    The save pill's form sends the property's groups (``groups``). A group added gets the property at the end of its
    order. Removing a group deletes the products' values for the property in that group (listener of the relation's
    ``pre_delete``), so it needs ``confirmed``, which the save pill sends after asking in a modal
    (PropertyGroupsRemoveConfirmView). Invalid or unknown ids and unconfirmed removals are refused with 400 and
    nothing is stored."""

    permission_required = "core.manage_shop"
    tab_name = "property_groups"
    help_anchor = "properties-management-property-groups"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Adds the groups of the property and the other groups, found by the search, by name."""
        ctx = super().get_context_data(**kwargs)
        property = ctx["property"]
        search = self.request.GET.get("filter", "").strip()
        offered = PropertyGroup.objects.exclude(properties=property).order_by("name", "pk")
        if search:
            offered = offered.filter(name__icontains=search)
        ctx.update(
            {
                "listed": property.groups.order_by("name", "pk"),
                "offered": offered,
                "filter": search,
                "form_action": self.with_next(self.request.path + self._list_query()),
            }
        )
        return ctx

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Store the groups sent, then redirect to the tab, keeping the sidebar's search and filter and ``next``."""
        property = self.get_property()
        try:
            group_ids = product_lists.parse_ids(request.POST.getlist("groups"))
            _save_groups(property, group_ids, bool(request.POST.get("confirmed")))
        except product_lists.InvalidIds as error:
            return HttpResponseBadRequest(str(error))
        messages.success(request, _("The property groups of the property have been saved."))
        url = reverse("lfs_manage_property_property_groups", kwargs={"id": property.pk})
        return HttpResponseRedirect(self.with_next(url + self._list_query()))


@transaction.atomic
def _save_groups(property: Property, group_ids: List[int], confirmed: bool) -> None:
    """Make the property belong to exactly the given groups; in a group it is added to, it comes last. Raises
    ``InvalidIds`` without changing anything for an unknown group, or when the property is removed from a group
    without ``confirmed`` (removing deletes the products' values for it in that group)."""
    known = set(PropertyGroup.objects.filter(pk__in=group_ids).values_list("pk", flat=True))
    unknown = [i for i in group_ids if i not in known]
    if unknown:
        raise product_lists.InvalidIds(f"Unknown property groups: {unknown}")
    stored = {gp.group_id: gp for gp in GroupsPropertiesRelation.objects.filter(property=property)}
    removed = [gp for group_id, gp in stored.items() if group_id not in group_ids]
    if removed and not confirmed:
        raise product_lists.InvalidIds("Removing property groups must be confirmed")
    for gp in removed:
        gp.delete()
    for group_id in group_ids:
        if group_id not in stored:
            last = GroupsPropertiesRelation.objects.filter(group_id=group_id).aggregate(Max("position"))
            position = (last["position__max"] or 0) + 10
            GroupsPropertiesRelation.objects.create(group_id=group_id, property=property, position=position)


class PropertyGroupsRemoveConfirmView(PermissionRequiredMixin, TemplateView):
    """Asks in the large modal to confirm saving the Property groups tab of a property while it removes groups
    (``group``, one or more of the property's), naming how many products lose their value for the property in each.
    The confirming button submits the tab's form with ``confirmed``."""

    template_name = "manage/property_groups/remove_confirm.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """The removed groups with the numbers of the property's values in them."""
        ctx = super().get_context_data(**kwargs)
        property = get_object_or_404(Property, pk=self.kwargs["id"])
        groups = (
            property.groups.filter(pk__in=[i for i in self.request.GET.getlist("group") if i.isdigit()])
            .annotate(
                product_count=Count(
                    "property_values__product",
                    distinct=True,
                    filter=Q(property_values__property=property),
                )
            )
            .order_by("name")
        )
        ctx.update(
            {
                "mode": "groups",
                "name": property.name,
                "items": [(group.name, group.product_count) for group in groups],
            }
        )
        return ctx


class PropertyProductsView(PermissionRequiredMixin, LoadOnScrollMixin, PropertyNavigationMixin, TemplateView):
    """Lists the products that have the property through its property groups, 25 at a time, loaded on scroll.
    Read-only.

    Each product appears once, by name, with the groups of the property it belongs to (``groups_with_property``).
    """

    permission_required = "core.manage_shop"
    tab_name = "products"
    help_anchor = "properties-management-products"
    paginate_by = 25
    rows_template_name = "manage/properties/tabs/_product_rows.html"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Adds the page of products asked for by the ``page`` parameter."""
        ctx = super().get_context_data(**kwargs)
        property = ctx["property"]
        products = (
            Product.objects.filter(property_groups__properties=property)
            .distinct()
            .order_by("name", "pk")
            .prefetch_related(
                Prefetch(
                    "property_groups",
                    queryset=PropertyGroup.objects.filter(properties=property).order_by("name"),
                    to_attr="groups_with_property",
                )
            )
        )
        ctx["products_page"] = get_page(self.request, products, self.paginate_by)
        return ctx

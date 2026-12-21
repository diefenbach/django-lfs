from decimal import Decimal
from typing import Dict, Any, List, Optional, Tuple, TypedDict
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db import transaction
from django.db.models import Count, Max, Prefetch, Q, QuerySet
from django.forms import Form
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest, HttpResponseRedirect, QueryDict
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views.generic import UpdateView, CreateView, DeleteView, RedirectView, TemplateView

from lfs.caching.listeners import invalidate_cache_group_id
from lfs.catalog.models import (
    GroupsPropertiesRelation,
    Product,
    ProductPropertyValue,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import PROPERTY_NUMBER_FIELD, PROPERTY_SELECT_FIELD, PROPERTY_TEXT_FIELD
from lfs.core.signals import property_type_changed
from lfs.core.money import round_money
from lfs.core.utils import atodecimal
from lfs.manage.load_on_scroll import LIST_PAGE_SIZE, LoadOnScrollMixin, get_page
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
        prop = Property.objects.filter(local=False).first()
        if prop is None:
            return reverse("lfs_manage_no_properties")
        return reverse("lfs_manage_property", kwargs={"id": prop.id})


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
        prop = getattr(self, "object", None) or self.get_property()

        ctx.update(
            {
                "property": prop,
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(prop),
                "back_to_product": self.back_to_product,
                "next_query": self.with_next(""),
                **self._get_navigation_context(prop),
            }
        )
        return ctx

    def _list_query(self) -> str:
        """Return the query string (with ``?``) that keeps the search and the filter of the sidebar, or ``""``."""
        params = {key: self.request.GET.get(key, "").strip() for key in ("q", "show")}
        params = {key: value for key, value in params.items() if value}
        return "?" + urlencode(params) if params else ""

    def _get_tabs(self, prop: Property) -> List[Tuple[str, str]]:
        """Returns the key and URL of each tab, keeping the search and the filter of the sidebar and ``next``."""
        suffix = self._list_query()
        return [
            (key, self.with_next(reverse(url_name, kwargs={"id": prop.pk}) + suffix))
            for key, url_name in [
                ("data", "lfs_manage_property"),
                ("property_groups", "lfs_manage_property_property_groups"),
                ("products", "lfs_manage_property_products"),
            ]
        ]

    def _get_navigation_context(self, prop: Property) -> Dict[str, Any]:
        """Return the sidebar's properties, its search, its filter and the query string its links keep."""
        return {
            "property": prop,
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
        """Adds the field types whose settings the page shows when they are chosen in the form, and the options of a
        select field as they are stored or, after a rejected save, as they were sent."""
        ctx = super().get_context_data(**kwargs)
        posted = self.request.POST if self.request.method == "POST" else None
        ctx.update(
            {
                "select_field_type": PROPERTY_SELECT_FIELD,
                "number_field_type": PROPERTY_NUMBER_FIELD,
                "option_rows": _option_rows(self.get_property(), posted),
            }
        )
        return ctx

    def get_success_url(self) -> str:
        """Stays on the data tab after successful save, keeping ``next``."""
        return self.with_next(reverse("lfs_manage_property", kwargs={"id": self.object.pk}))

    def form_valid(self, form):
        """Saves the property and, for a select field that stays one, its options (see ``_save_options``); shows the
        form again with the error when the options cannot be saved."""
        stored = self.get_object()
        old_type = stored.type
        error: Optional[OptionsError] = None
        with transaction.atomic():
            response = super().form_valid(form)
            if stored.is_select_field and self.object.is_select_field:
                try:
                    _save_options(self.object, self.request.POST)
                except OptionsError as options_error:
                    transaction.set_rollback(True)
                    error = options_error
        if error is not None:
            form.add_error(None, str(error))
            return self.form_invalid(form)

        # Send signal only when the type changed as all values are deleted.
        if old_type != self.object.type:
            property_type_changed.send(self.object)

        # invalidate global properties version number (all product property caches will be invalidated)
        invalidate_cache_group_id("global-properties-version")

        self._update_property_positions()
        messages.success(self.request, pgettext_lazy("manage", "Property has been saved."))
        return response

    def _update_property_positions(self):
        """Updates position of properties."""
        for i, prop in enumerate(Property.objects.exclude(local=True)):
            prop.position = (i + 1) * 10
            prop.save()


class PropertyCreateView(HtmxRedirectMixin, SuccessMessageMixin, PermissionRequiredMixin, CreateView):
    """Provides a form to add a new property."""

    model = Property
    form_class = PropertyAddForm
    template_name = "manage/properties/add_property.html"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Property has been added.")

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
        for i, prop in enumerate(Property.objects.exclude(local=True)):
            prop.position = (i + 1) * 10
            prop.save()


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
    success_message = pgettext_lazy("manage", "Property has been deleted.")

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
        for i, prop in enumerate(Property.objects.exclude(local=True)):
            prop.position = (i + 1) * 10
            prop.save()


class NoPropertiesView(PermissionRequiredMixin, TemplateView):
    """Displays that no properties exist."""

    template_name = "manage/properties/no_properties.html"
    permission_required = "core.manage_shop"


class OptionRow(TypedDict):
    """An option as the Data tab shows it: a stored one (``id``) or a new one staged before saving (``id`` None)."""

    id: Optional[int]
    name: str
    price: str
    removed: bool


def _option_rows(prop: Property, data: Optional[QueryDict]) -> List[OptionRow]:
    """The options the Data tab shows: the stored ones, or, after a rejected save (``data``), the options as they were
    sent, with their names and prices, the marks to remove them and the new ones."""
    rows: List[OptionRow] = []
    removed = data.getlist("remove_option") if data is not None else []
    for option in prop.options.all():
        row: OptionRow = {
            "id": option.pk,
            "name": option.name,
            "price": str(option.price or 0),
            "removed": str(option.pk) in removed,
        }
        if data is not None and f"option-{option.pk}-name" in data:
            row["name"] = data[f"option-{option.pk}-name"]
            row["price"] = data.get(f"option-{option.pk}-price", "")
        rows.append(row)
    if data is not None:
        for name, price in zip(data.getlist("new_option_name"), data.getlist("new_option_price")):
            rows.append({"id": None, "name": name, "price": price, "removed": False})
    return rows


class OptionsError(ValueError):
    """Raised when the options sent with the Data tab of a select field cannot be saved; nothing has been changed."""


def _price(value: str) -> Decimal:
    """The price of an option as typed, without sign and rounded half up to cents (empty is 0). Raises
    ``OptionsError`` for a value that is no number or does not fit the price field."""
    if not value.strip():
        return Decimal("0.00")
    field = PropertyOption._meta.get_field("price")
    try:
        price = round_money(abs(atodecimal(value)))
    except (ArithmeticError, TypeError, ValueError):
        price = None
    if price is None or price >= Decimal(10) ** (field.max_digits - field.decimal_places):
        raise OptionsError(pgettext_lazy("manage", "The price of an option must be a number."))
    return price


def _save_options(prop: Property, data: QueryDict) -> None:
    """Store the options of a select field as sent with the Data tab: the name and price of each stored option
    (``option-<id>-name``, ``option-<id>-price``), the options to remove (``remove_option``) and the new ones
    (``new_option_name`` and ``new_option_price``, in pairs), which come last. Removing an option deletes the products'
    values that have it (listener of its ``pre_delete``), so it needs ``confirmed``. Raises ``OptionsError`` for an
    empty name, a price that is no number, an option of another property, new names and prices that do not pair up, or
    an unconfirmed removal."""
    options = {option.pk: option for option in prop.options.all()}
    removed_values = data.getlist("remove_option")
    if not all(value.isdigit() and int(value) in options for value in removed_values):
        raise OptionsError(pgettext_lazy("manage", "Unknown option."))
    removed = [int(value) for value in removed_values]
    new_names, new_prices = data.getlist("new_option_name"), data.getlist("new_option_price")
    if len(new_names) != len(new_prices):
        raise OptionsError(pgettext_lazy("manage", "Unknown option."))
    if removed and not data.get("confirmed"):
        raise OptionsError(pgettext_lazy("manage", "Deleting options must be confirmed. Nothing has been saved."))
    for option_id, option in options.items():
        if option_id in removed:
            option.delete()
            continue
        if f"option-{option_id}-name" not in data:
            continue
        option.name = data[f"option-{option_id}-name"].strip()
        option.price = _price(data.get(f"option-{option_id}-price", ""))
        if not option.name:
            raise OptionsError(pgettext_lazy("manage", "An option needs a name."))
        option.save()
    position = max([o.position for o in options.values()] + [0])
    for name, price in zip(new_names, new_prices):
        if not name.strip():
            raise OptionsError(pgettext_lazy("manage", "An option needs a name."))
        position += 10
        PropertyOption.objects.create(property=prop, name=name.strip(), price=_price(price), position=position)
    for i, option in enumerate(prop.options.all()):
        option.position = (i + 1) * 10
        option.save()
    invalidate_cache_group_id("global-properties-version")


class PropertyOptionsRemoveConfirmView(PermissionRequiredMixin, TemplateView):
    """Asks in the large modal to confirm saving the Data tab of a select field while it removes options
    (``option``), naming how many products lose each as their value. The confirming button submits the tab's form
    with ``confirmed``."""

    template_name = "manage/property_groups/remove_confirm.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """The removed options with the numbers of products that have them."""
        ctx = super().get_context_data(**kwargs)
        prop = get_object_or_404(Property, pk=self.kwargs["id"])
        options = prop.options.filter(pk__in=[i for i in self.request.GET.getlist("option") if i.isdigit()])
        items = [
            (
                option.name,
                ProductPropertyValue.objects.filter(property=prop, value=str(option.pk))
                .values("product")
                .distinct()
                .count(),
            )
            for option in options
        ]
        ctx.update({"mode": "options", "name": prop.name, "items": items, "form_id": "property-form"})
        return ctx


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
        prop = ctx["property"]
        search = self.request.GET.get("filter", "").strip()
        offered = PropertyGroup.objects.exclude(properties=prop).order_by("name", "pk")
        if search:
            offered = offered.filter(name__icontains=search)
        ctx.update(
            {
                "listed": prop.groups.order_by("name", "pk"),
                "offered": offered,
                "filter": search,
                "form_action": self.with_next(self.request.path + self._list_query()),
            }
        )
        return ctx

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Store the groups sent, then redirect to the tab, keeping the sidebar's search and filter and ``next``."""
        prop = self.get_property()
        try:
            group_ids = product_lists.parse_ids(request.POST.getlist("groups"))
            _save_groups(prop, group_ids, bool(request.POST.get("confirmed")))
        except product_lists.InvalidIds as error:
            return HttpResponseBadRequest(str(error))
        messages.success(request, pgettext_lazy("manage", "The property groups of the property have been saved."))
        url = reverse("lfs_manage_property_property_groups", kwargs={"id": prop.pk})
        return HttpResponseRedirect(self.with_next(url + self._list_query()))


@transaction.atomic
def _save_groups(prop: Property, group_ids: List[int], confirmed: bool) -> None:
    """Make the property belong to exactly the given groups; in a group it is added to, it comes last. Raises
    ``InvalidIds`` without changing anything for an unknown group, or when the property is removed from a group
    without ``confirmed`` (removing deletes the products' values for it in that group)."""
    known = set(PropertyGroup.objects.filter(pk__in=group_ids).values_list("pk", flat=True))
    unknown = [i for i in group_ids if i not in known]
    if unknown:
        raise product_lists.InvalidIds(f"Unknown property groups: {unknown}")
    stored = {gp.group_id: gp for gp in GroupsPropertiesRelation.objects.filter(property=prop)}
    removed = [gp for group_id, gp in stored.items() if group_id not in group_ids]
    if removed and not confirmed:
        raise product_lists.InvalidIds("Removing property groups must be confirmed")
    for gp in removed:
        gp.delete()
    for group_id in group_ids:
        if group_id not in stored:
            last = GroupsPropertiesRelation.objects.filter(group_id=group_id).aggregate(Max("position"))
            position = (last["position__max"] or 0) + 10
            GroupsPropertiesRelation.objects.create(group_id=group_id, property=prop, position=position)


class PropertyGroupsRemoveConfirmView(PermissionRequiredMixin, TemplateView):
    """Asks in the large modal to confirm saving the Property groups tab of a property while it removes groups
    (``group``, one or more of the property's), naming how many products lose their value for the property in each.
    The confirming button submits the tab's form with ``confirmed``."""

    template_name = "manage/property_groups/remove_confirm.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        """The removed groups with the numbers of the property's values in them."""
        ctx = super().get_context_data(**kwargs)
        prop = get_object_or_404(Property, pk=self.kwargs["id"])
        groups = (
            prop.groups.filter(pk__in=[i for i in self.request.GET.getlist("group") if i.isdigit()])
            .annotate(
                product_count=Count("property_values__product", distinct=True, filter=Q(property_values__property=prop))
            )
            .order_by("name")
        )
        ctx.update(
            {
                "mode": "groups",
                "name": prop.name,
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
    paginate_by = LIST_PAGE_SIZE
    rows_template_name = "manage/properties/tabs/_product_rows.html"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Adds the page of products asked for by the ``page`` parameter."""
        ctx = super().get_context_data(**kwargs)
        prop = ctx["property"]
        products = (
            Product.objects.filter(property_groups__properties=prop)
            .distinct()
            .order_by("name", "pk")
            .prefetch_related(
                Prefetch(
                    "property_groups",
                    queryset=PropertyGroup.objects.filter(properties=prop).order_by("name"),
                    to_attr="groups_with_property",
                )
            )
        )
        ctx["products_page"] = get_page(self.request, products, self.paginate_by)
        return ctx

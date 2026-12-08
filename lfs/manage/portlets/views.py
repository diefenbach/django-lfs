"""The Portlets tab of the shop, pages, categories, products and manufacturers.

Nothing on the tab is stored before the save pill: portlets are moved and sorted on the page, the add and edit forms
only validate a portlet and put its row on the page (with the form's data in the row), removed portlets are marked,
and one save stores all of it together with the blocked parent slots (``SavePortletsView``).
"""

import re
from typing import TypedDict
from urllib.parse import urlencode
from uuid import uuid4

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.contenttypes.models import ContentType
from django.db import models, transaction
from django.forms import Form, ModelChoiceField
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest, QueryDict
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.functional import Promise
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views.generic import View

import portlets.utils
from portlets.models import Portlet, PortletAssignment, PortletBlocking, PortletRegistration, Slot

from lfs.portlet.utils import slot_portlets


def get_portlet_management_url(obj: models.Model) -> str:
    """Returns the URL of the Portlets tab of ``obj``."""
    from lfs.catalog.models import Category, Product
    from lfs.core.models import Shop
    from lfs.manufacturer.models import Manufacturer
    from lfs.page.models import Page

    if isinstance(obj, Page):
        return reverse("lfs_manage_page_portlets", kwargs={"id": obj.id})
    elif isinstance(obj, Category):
        return reverse("lfs_manage_category_portlets", kwargs={"id": obj.id})
    elif isinstance(obj, Product):
        return reverse("lfs_manage_product_portlets", kwargs={"id": obj.id})
    elif isinstance(obj, Manufacturer):
        return reverse("lfs_manage_manufacturer_portlets", kwargs={"id": obj.id})
    elif isinstance(obj, Shop):
        return reverse("lfs_manage_shop_portlets")
    else:
        # Fallback to page portlets for unknown object types
        return reverse("lfs_manage_page_portlets", kwargs={"id": 1})


def registered_portlet_class(portlet_type: str) -> type:
    """Returns the model class of an active, registered portlet type.

    The type comes from the request, so any other model name raises ContentType.DoesNotExist.
    """
    if not PortletRegistration.objects.filter(type=portlet_type.lower(), active=True).exists():
        raise ContentType.DoesNotExist()
    for ct in ContentType.objects.filter(model=portlet_type.lower()):
        model_class = ct.model_class()
        if model_class is not None and hasattr(model_class, "form"):
            return model_class
    raise ContentType.DoesNotExist()


def portlet_type_name(portlet_type: str) -> str:
    """Returns the name of a portlet type in the active language, for the tiles, rows and dialogs of the tab.

    That is the translated ``name`` of the portlet class where it has one (``LatestPortlet.name``); otherwise the name
    the type was registered with, translated where the catalogs know it, because registered names ("Latest Products",
    or those of add-ons) are not all in the catalogs.
    """
    portlet_type = portlet_type.lower()
    for ct in ContentType.objects.filter(model=portlet_type):
        model_class = ct.model_class()
        if model_class is not None and issubclass(model_class, Portlet):
            name = getattr(model_class, "name", None)
            if isinstance(name, (str, Promise)) and name:
                return str(name)
    registered = PortletRegistration.objects.filter(type=portlet_type).values_list("name", flat=True).first()
    return gettext(registered) if registered else portlet_type


# Bootstrap icon of each portlet type that comes with LFS in the palette of the portlets tab; other portlet types
# (from add-ons) get PORTLET_ICON_DEFAULT.
PORTLET_ICONS = {
    "averageratingportlet": "bi-star-half",
    "cartportlet": "bi-cart3",
    "categoriesportlet": "bi-diagram-3",
    "deliverytimeportlet": "bi-truck",
    "featuredportlet": "bi-star",
    "filterportlet": "bi-funnel",
    "forsaleportlet": "bi-tag",
    "latestportlet": "bi-stars",
    "pagesportlet": "bi-file-earmark-text",
    "recentproductsportlet": "bi-clock-history",
    "relatedproductsportlet": "bi-link-45deg",
    "textportlet": "bi-text-paragraph",
    "topsellerportlet": "bi-graph-up-arrow",
}
PORTLET_ICON_DEFAULT = "bi-puzzle"


def portlet_icon(portlet_type: str) -> str:
    """Return the Bootstrap icon of a portlet type (its class name, in any case)."""
    return PORTLET_ICONS.get(portlet_type.lower(), PORTLET_ICON_DEFAULT)


# The key of a portlet on the tab: "pa-<id>" for a stored portlet assignment, "new-<token>" for one added on the page.
PORTLET_KEY = re.compile(r"^(?:pa-(\d+)|new-[A-Za-z0-9]{1,32})$")


class PortletTile(TypedDict):
    """A portlet type in the palette of the portlets tab."""

    type: str
    name: str
    icon: str


class PortletRow(TypedDict):
    """A portlet in a slot of the portlets tab (``manage/portlets/portlet_row.html``).

    ``data`` holds the staged values of its form (urlencoded, for an added portlet with ``portlet_type``), sent with
    the save; it is empty for a stored portlet that was not changed.
    """

    key: str
    slot_id: int
    icon: str
    type_name: str
    title: str
    data: str
    stored: bool
    changed: bool
    edit_url: str


class InheritedPortletRow(TypedDict):
    """A portlet that the object inherits in a slot of the portlets tab, shown read-only with the object it is
    assigned to (``owner_url``: that object's Portlets tab)."""

    icon: str
    type_name: str
    title: str
    owner_name: str
    owner_url: str


def portlet_form_data(post: QueryDict, portlet_type: str = "") -> str:
    """Returns the fields of a portlet's form (prefix ``portlet-``) from ``post`` urlencoded, led by the portlet type
    of an added portlet."""
    items: list[tuple[str, str]] = [("portlet_type", portlet_type)] if portlet_type else []
    for name, values in post.lists():
        if name.startswith("portlet-"):
            items += [(name, value) for value in values]
    return urlencode(items)


def portlet_defaults(form: Form, title: str) -> QueryDict:
    """Returns the data of an untouched portlet form, as a browser would send it: its initial values, with ``title``
    for its title field. Checkboxes that are off are left out."""
    data = QueryDict(mutable=True)
    for field in form:
        value = field.value()
        if value is None or value is False:
            continue
        if value is True:
            data[field.html_name] = "on"
        elif isinstance(value, (list, tuple)):
            data.setlist(field.html_name, [str(v) for v in value])
        else:
            data[field.html_name] = str(value)
    if "title" in form.fields:
        data[form["title"].html_name] = title
    return data


def render_row(request: HttpRequest, row: PortletRow, position: str = "") -> HttpResponse:
    """Renders a validated portlet's row into the staging area of the tab, from where portlets.js puts it into its
    slot (at ``position`` for a new portlet dropped there) and closes the modal."""
    response = render(request, "manage/portlets/portlet_row.html", {"row": row, "position": position})
    response["HX-Retarget"] = "#portlet-staging"
    response["HX-Reswap"] = "innerHTML"
    return response


class PortletsInlineView(PermissionRequiredMixin, View):
    """Displays the portlets tab of the given object."""

    permission_required = "core.manage_shop"
    template_name = "manage/portlets/portlets_inline.html"

    def get(self, request, obj, template_name=None):
        """Render portlets inline for the given object."""
        if template_name is None:
            template_name = self.template_name

        ct = ContentType.objects.get_for_model(obj)

        try:
            parent_for_portlets = obj.get_parent_for_portlets()
        except AttributeError:
            parent_for_portlets = None

        slots = portlets.utils.get_slots(obj)
        # get_slots gives the registered name of a portlet's type; registered names are unique.
        types = {name: portlet_type for portlet_type, name in portlets.utils.get_registered_portlets().items()}
        names: dict[str, str] = {}

        def type_name(portlet_type: str) -> str:
            """The name of the portlet type, looked up once per type."""
            if portlet_type not in names:
                names[portlet_type] = portlet_type_name(portlet_type)
            return names[portlet_type]

        slot_objects = Slot.objects.in_bulk([slot["id"] for slot in slots["items"]])
        for slot in slots["items"]:
            # What the shop inherits, also while the object blocks the slot: the tab marks it then.
            slot["inherited"] = [
                InheritedPortletRow(
                    icon=portlet_icon(portlet.__class__.__name__),
                    type_name=type_name(portlet.__class__.__name__.lower()),
                    title=portlet.title,
                    owner_name=getattr(owner, "name", "") or getattr(owner, "title", "") or str(owner),
                    owner_url=get_portlet_management_url(owner),
                )
                for owner, portlet in (
                    slot_portlets(slot_objects[slot["id"]], obj) if parent_for_portlets is not None else []
                )
                if owner is not obj
            ]
            slot["rows"] = [
                PortletRow(
                    key=f"pa-{portlet['pa_id']}",
                    slot_id=slot["id"],
                    icon=portlet_icon(types[portlet["type"]]),
                    type_name=type_name(types[portlet["type"]]),
                    title=portlet["title"],
                    data="",
                    stored=True,
                    changed=False,
                    edit_url=reverse("lfs_edit_portlet", kwargs={"portletassignment_id": portlet["pa_id"]}),
                )
                for portlet in slot["portlets"]
            ]

        return render_to_string(
            template_name,
            request=request,
            context={
                "slots": slots,
                "parent_for_portlets": parent_for_portlets,
                "portlet_tiles": [
                    PortletTile(
                        type=pr.type,
                        name=type_name(pr.type),
                        icon=portlet_icon(pr.type),
                    )
                    for pr in PortletRegistration.objects.filter(active=True)
                ],
                "object": obj,
                "object_type_id": ct.id,
            },
        )


class SavePortletsView(PermissionRequiredMixin, View):
    """Stores the portlets tab of an object in one transaction: its portlets in their slots and order, the added and
    changed ones with their form data, and its blocked parent slots; portlets of the object left out are deleted.

    ``portlets`` lists ``<slot id>:<key>`` in the order of the slots' rows; ``data-<key>`` holds the form data of an
    added or changed portlet; ``block_slot`` the blocked slots. Any invalid part refuses the whole save with 400 and
    stores nothing.
    """

    permission_required = "core.manage_shop"

    def post(self, request, object_type_id, object_id):
        """Store the tab, or refuse it as a whole."""
        try:
            object_ct = ContentType.objects.get(pk=object_type_id)
            obj = object_ct.get_object_for_this_type(pk=object_id)
        except ContentType.DoesNotExist:
            return HttpResponseBadRequest("Invalid content type.")

        stored = {pa.id: pa for pa in PortletAssignment.objects.filter(content_type=object_ct, content_id=obj.id)}
        slots = {str(slot.id): slot for slot in Slot.objects.all()}

        plan: list[tuple[Slot, PortletAssignment | None, Form | None]] = []
        seen: set[str] = set()
        for value in request.POST.getlist("portlets"):
            slot_id, _sep, key = value.partition(":")
            match = PORTLET_KEY.match(key)
            if slot_id not in slots or match is None or key in seen:
                return HttpResponseBadRequest("Invalid portlet.")
            seen.add(key)
            data = request.POST.get(f"data-{key}")
            if match.group(1):
                pa = stored.get(int(match.group(1)))
                if pa is None:
                    return HttpResponseBadRequest("Invalid portlet.")
                form = None if data is None else pa.portlet.form(prefix="portlet", data=QueryDict(data))
            else:
                if data is None:
                    return HttpResponseBadRequest("Invalid portlet.")
                fields = QueryDict(data)
                try:
                    portlet_class = registered_portlet_class(fields.get("portlet_type", ""))
                except ContentType.DoesNotExist:
                    return HttpResponseBadRequest("Invalid portlet type.")
                pa, form = None, portlet_class().form(prefix="portlet", data=fields)
            if form is not None and not form.is_valid():
                return HttpResponseBadRequest("Invalid portlet data.")
            plan.append((slots[slot_id], pa, form))

        blocked = request.POST.getlist("block_slot")
        if any(slot_id not in slots for slot_id in blocked):
            return HttpResponseBadRequest("Invalid slot.")

        with transaction.atomic():
            kept = {pa.id for _slot, pa, _form in plan if pa is not None}
            PortletAssignment.objects.filter(pk__in=set(stored) - kept).delete()

            positions: dict[int, int] = {}
            for slot, pa, form in plan:
                if pa is None:
                    pa = PortletAssignment(slot=slot, content=obj, portlet=form.save())
                elif form is not None:
                    form.save()
                positions[slot.id] = positions.get(slot.id, 0) + 10
                pa.slot = slot
                pa.position = positions[slot.id]
                pa.save()

            PortletBlocking.objects.filter(content_type=object_ct, content_id=obj.id).exclude(
                slot_id__in=blocked
            ).delete()
            for slot_id in blocked:
                PortletBlocking.objects.get_or_create(slot=slots[slot_id], content_type=object_ct, content_id=obj.id)

        messages.success(request, _("Portlets have been saved."))
        return redirect(get_portlet_management_url(obj))


class RemovePortletsConfirmView(PermissionRequiredMixin, View):
    """Asks in the large modal to confirm saving the portlets tab while it deletes portlets (``portlet``, ids of the
    object's portlet assignments). The confirming button submits the tab's form with ``confirmed``."""

    permission_required = "core.manage_shop"

    def get(self, request, object_type_id, object_id):
        """Show the portlets that saving deletes."""
        ids = [i for i in request.GET.getlist("portlet") if i.isdigit()]
        assignments = PortletAssignment.objects.filter(
            content_type_id=object_type_id, content_id=object_id, pk__in=ids
        ).order_by("slot", "position")
        return render(request, "manage/portlets/remove_portlets.html", {"assignments": assignments})


class AddPortletView(PermissionRequiredMixin, View):
    """Adds a new portlet of the object with given type and id to the tab as a row (``render_row``); nothing is stored
    before the tab is saved.

    A portlet type dropped into a slot posts ``defaults``: the portlet gets the defaults of its form and its type's
    name as title, at the slot and position (index within the slot) it was dropped at, ``slot`` and ``position``;
    without them (a click on the tile) at the end of the first slot. Only a type whose form is invalid with its
    defaults comes back as its form instead, to be filled in. The form also edits a portlet added on the page, which
    passes its ``key`` and its staged form ``data``; ``Apply`` validates it and puts its row on the tab again.
    """

    permission_required = "core.manage_shop"
    template_name = "manage/portlets/portlet_add.html"

    def render_form(
        self,
        request: HttpRequest,
        form: Form,
        object_ct: ContentType,
        object_id: int,
        portlet_type: str,
        slot_id: str,
        position: str,
        key: str,
        slot_error: str = "",
        adding: bool = False,
    ) -> HttpResponse:
        """Renders the form of a new portlet with the slot, position and key kept for ``Apply``; an invalid slot is
        shown as an error of the form. ``adding``: a dropped portlet that needs input, not one edited again."""
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "object_id": object_id,
                "object_type_id": object_ct.id,
                "portlet_type": portlet_type,
                "portlet_type_name": portlet_type_name(portlet_type),
                "slot_id": slot_id,
                "position": position,
                "key": key,
                "slot_error": slot_error,
                "adding": adding,
            },
        )

    def get(self, request, object_type_id, object_id):
        """Display the add portlet form."""
        # Get content type to which the portlet should be added
        try:
            object_ct = ContentType.objects.get(pk=object_type_id)
            object_ct.get_object_for_this_type(pk=object_id)  # the object must exist
        except ContentType.DoesNotExist:
            return HttpResponse("<div class='alert alert-danger'>Invalid content type.</div>")

        # Get the portlet type, for a portlet added on the page and edited again from its staged data
        data = request.GET.get("data")
        portlet_type = request.GET.get("portlet_type") or QueryDict(data or "").get("portlet_type", "")

        # Check if portlet_type is empty
        if not portlet_type:
            return HttpResponse("<div class='alert alert-warning'>Please select a portlet type.</div>")

        try:
            mc = registered_portlet_class(portlet_type)
        except ContentType.DoesNotExist:
            return HttpResponse("<div class='alert alert-danger'>Invalid portlet type.</div>")

        return self.render_form(
            request,
            mc().form(prefix="portlet", data=QueryDict(data) if data else None),
            object_ct,
            object_id,
            portlet_type,
            request.GET.get("slot", ""),
            request.GET.get("position", ""),
            request.GET.get("key", ""),
        )

    def post(self, request, object_type_id, object_id):
        """Validate the form, or the defaults of a dropped portlet type: show the form with its errors, or put the new
        portlet's row on the tab.

        An unknown slot shows the form again.
        """
        # Get content type to which the portlet should be added
        try:
            object_ct = ContentType.objects.get(pk=object_type_id)
            object_ct.get_object_for_this_type(pk=object_id)  # the object must exist
        except ContentType.DoesNotExist:
            return HttpResponse("<div class='alert alert-danger'>Invalid content type.</div>")

        # Get the portlet type
        portlet_type = request.POST.get("portlet_type", "")

        # Check if portlet_type is empty
        if not portlet_type:
            return HttpResponse("<div class='alert alert-warning'>Please select a portlet type.</div>")

        try:
            mc = registered_portlet_class(portlet_type)
        except ContentType.DoesNotExist:
            return HttpResponse("<div class='alert alert-danger'>Invalid portlet type.</div>")

        post = request.POST.copy()
        adding = bool(post.get("defaults") or post.get("adding"))
        if post.pop("defaults", None):
            post.update(portlet_defaults(mc().form(prefix="portlet"), portlet_type_name(portlet_type)))
            if not post.get("slot"):
                post["slot"] = str(Slot.objects.values_list("id", flat=True).first() or "")
        form = mc().form(prefix="portlet", data=post)
        slot_id = post.get("slot", "")
        position = post.get("position", "")
        key = request.POST.get("key", "")
        if not key.startswith("new-") or not PORTLET_KEY.match(key):
            key = f"new-{uuid4().hex[:12]}"
        slot = Slot.objects.filter(pk=slot_id).first() if slot_id.isdigit() else None

        if slot is None or not form.is_valid():
            return self.render_form(
                request,
                form,
                object_ct,
                object_id,
                portlet_type,
                slot_id,
                position,
                key,
                slot_error=ModelChoiceField.default_error_messages["invalid_choice"] if slot is None else "",
                adding=adding,
            )

        row = PortletRow(
            key=key,
            slot_id=slot.id,
            icon=portlet_icon(portlet_type),
            type_name=portlet_type_name(portlet_type),
            title=form.cleaned_data.get("title", ""),
            data=portlet_form_data(post, portlet_type),
            stored=False,
            changed=False,
            edit_url=reverse("lfs_add_portlet", kwargs={"object_type_id": object_ct.id, "object_id": object_id}),
        )
        return render_row(request, row, position)


class EditPortletView(PermissionRequiredMixin, View):
    """The form to change the portlet of the given portlet assignment. ``Apply`` validates it and puts the portlet's
    row on the tab again, marked as changed (``render_row``); nothing is stored before the tab is saved. Staged values
    of the portlet come back as ``data``."""

    permission_required = "core.manage_shop"
    template_name = "manage/portlets/portlet_edit.html"

    def render_form(self, request: HttpRequest, pa: PortletAssignment, form: Form, slot_id: str) -> HttpResponse:
        """Renders the edit form with the slot the portlet's row is in, kept for ``Apply``."""
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "portletassigment_id": pa.id,
                "portlet_type_name": portlet_type_name(pa.portlet.__class__.__name__),
                "slot_id": slot_id,
            },
        )

    def get(self, request, portletassignment_id):
        """Display the edit portlet form."""
        try:
            pa = PortletAssignment.objects.get(pk=portletassignment_id)
        except PortletAssignment.DoesNotExist:
            return HttpResponse("<div class='alert alert-danger'>Portlet not found.</div>")

        data = request.GET.get("data")
        form = pa.portlet.form(prefix="portlet", data=QueryDict(data) if data else None)
        return self.render_form(request, pa, form, request.GET.get("slot", str(pa.slot_id)))

    def post(self, request, portletassignment_id):
        """Validate the form: show it again with its errors, or put the changed portlet's row on the tab."""
        try:
            pa = PortletAssignment.objects.get(pk=portletassignment_id)
        except PortletAssignment.DoesNotExist:
            return HttpResponse("<div class='alert alert-danger'>Portlet not found.</div>")

        form = pa.portlet.form(prefix="portlet", data=request.POST)
        slot_id = request.POST.get("slot", "")
        slot = Slot.objects.filter(pk=slot_id).first() if slot_id.isdigit() else None
        if slot is None or not form.is_valid():
            return self.render_form(request, pa, form, slot_id)

        row = PortletRow(
            key=f"pa-{pa.id}",
            slot_id=slot.id,
            icon=portlet_icon(pa.portlet.__class__.__name__),
            type_name=portlet_type_name(pa.portlet.__class__.__name__),
            title=form.cleaned_data.get("title", ""),
            data=portlet_form_data(request.POST),
            stored=True,
            changed=True,
            edit_url=reverse("lfs_edit_portlet", kwargs={"portletassignment_id": pa.id}),
        )
        return render_row(request, row)

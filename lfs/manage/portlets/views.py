import json
from typing import TypedDict

# django imports
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.contenttypes.models import ContentType
from django.forms import Form, ModelChoiceField
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render, redirect
from django.template.loader import render_to_string
from django.utils.translation import gettext_lazy as _
from django.views.generic import View
from django.contrib import messages
from django.urls import reverse

# portlets imports
import portlets.utils
from portlets.models import PortletAssignment
from portlets.models import PortletBlocking
from portlets.models import PortletRegistration
from portlets.models import Slot

# lfs imports
from lfs.core.utils import LazyEncoder


def get_portlet_management_url(obj):
    """Returns the correct portlet management URL based on the object type."""
    from lfs.page.models import Page
    from lfs.catalog.models import Category
    from lfs.manufacturer.models import Manufacturer
    from lfs.core.models import Shop

    if isinstance(obj, Page):
        return reverse("lfs_manage_page_portlets", kwargs={"id": obj.id})
    elif isinstance(obj, Category):
        return reverse("lfs_manage_category_portlets", kwargs={"id": obj.id})
    elif isinstance(obj, Manufacturer):
        return reverse("lfs_manage_manufacturer_portlets", kwargs={"id": obj.id})
    elif isinstance(obj, Shop):
        return reverse("lfs_manage_shop_portlets")
    else:
        # Fallback to page portlets for unknown object types
        return reverse("lfs_manage_page_portlets", kwargs={"id": 1})


def update_portlet_positions(pa):
    """Updates the portlet positions for a content object and a slot.

    **Parameters:**

        pa
            PortletAssignment which contains the slot and the content object
            in question.

    **Permission:**

        None (as this is not called from outside)
    """
    queryset = PortletAssignment.objects.filter(
        content_type=pa.content_type, content_id=pa.content_id, slot=pa.slot
    ).order_by("position")

    for i, portlet in enumerate(queryset):
        portlet.position = (i + 1) * 10
        portlet.save()


# =============================================================================
# Class-Based Views
# =============================================================================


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


class PortletTile(TypedDict):
    """A portlet type in the palette of the portlets tab."""

    type: str
    name: str
    icon: str


class PortletsInlineView(PermissionRequiredMixin, View):
    """Displays the assigned portlets for given object."""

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

        if parent_for_portlets:
            parent_slots = portlets.utils.get_slots(parent_for_portlets)
        else:
            parent_slots = None

        return render_to_string(
            template_name,
            request=request,
            context={
                "slots": portlets.utils.get_slots(obj),
                "parent_slots": parent_slots,
                "parent_for_portlets": parent_for_portlets,
                "portlet_tiles": [
                    PortletTile(type=pr.type, name=pr.name, icon=PORTLET_ICONS.get(pr.type, PORTLET_ICON_DEFAULT))
                    for pr in PortletRegistration.objects.filter(active=True)
                ],
                "object": obj,
                "object_type_id": ct.id,
            },
        )


class UpdatePortletsView(PermissionRequiredMixin, View):
    """Update portlets blocking."""

    permission_required = "core.manage_shop"

    def post(self, request, object_type_id, object_id):
        """Update portlet blocking settings."""
        # Get content type to which the portlet should be added
        try:
            object_ct = ContentType.objects.get(pk=object_type_id)
            obj = object_ct.get_object_for_this_type(pk=object_id)
        except ContentType.DoesNotExist:
            return HttpResponse("<div class='alert alert-danger'>Invalid content type.</div>")

        blocked_slots = request.POST.getlist("block_slot")

        # Delete all slots that were NOT checked
        PortletBlocking.objects.filter(content_type_id=object_type_id, content_id=object_id).exclude(
            slot_id__in=blocked_slots
        ).delete()

        for slot in Slot.objects.filter(id__in=blocked_slots):
            PortletBlocking.objects.get_or_create(slot=slot, content_type_id=object_type_id, content_id=object_id)

        # Check if this is an AJAX request
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            result = json.dumps(
                {
                    "html": [["#portlets", PortletsInlineView().get(request, obj)]],
                    "message": _("Portlet has been updated."),
                },
                cls=LazyEncoder,
            )
            return HttpResponse(result, content_type="application/json")
        else:
            # Regular form submission - redirect back to the portlets page
            messages.success(request, _("Portlet has been updated."))
            return redirect(get_portlet_management_url(obj))


def insert_portlet_assignment(pa: PortletAssignment, index: str | None) -> None:
    """Moves the new portlet assignment ``pa`` to ``index`` among the other portlets of its slot and object and
    renumbers the slot.

    ``index`` comes from the request: 0 puts the portlet at the top. Anything that is not a number between 0 and the
    number of the other portlets puts it at the end.
    """
    others = list(
        PortletAssignment.objects.filter(content_type=pa.content_type, content_id=pa.content_id, slot=pa.slot)
        .exclude(pk=pa.pk)
        .order_by("position")
    )
    try:
        position = int(index or "")
    except ValueError:
        position = len(others)
    if not 0 <= position <= len(others):
        position = len(others)

    others.insert(position, pa)
    for i, assignment in enumerate(others):
        assignment.position = (i + 1) * 10
        assignment.save()


class AddPortletView(PermissionRequiredMixin, View):
    """Form and logic to add a new portlet to the object with given type and id.

    The form opens with the slot and the position (index within the slot) the portlet type was dropped at, both
    passed as ``slot`` and ``position``; without them the first slot is chosen and the portlet goes to the end.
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
        slot_error: str = "",
    ) -> HttpResponse:
        """Renders the add form with the given slot selected and the position kept for the save."""
        try:
            portlet_type_name = PortletRegistration.objects.get(type=portlet_type).name
        except PortletRegistration.DoesNotExist:
            portlet_type_name = portlet_type

        return render(
            request,
            self.template_name,
            {
                "form": form,
                "object_id": object_id,
                "object_type_id": object_ct.id,
                "portlet_type": portlet_type,
                "portlet_type_name": portlet_type_name,
                "slots": [
                    {"id": slot.id, "name": slot.name, "selected": str(slot.id) == slot_id}
                    for slot in Slot.objects.all()
                ],
                "position": position,
                "slot_error": slot_error,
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

        # Get the portlet type
        portlet_type = request.GET.get("portlet_type", "")

        # Check if portlet_type is empty
        if not portlet_type:
            return HttpResponse("<div class='alert alert-warning'>Please select a portlet type.</div>")

        try:
            mc = registered_portlet_class(portlet_type)
        except ContentType.DoesNotExist:
            return HttpResponse("<div class='alert alert-danger'>Invalid portlet type.</div>")

        return self.render_form(
            request,
            mc().form(prefix="portlet"),
            object_ct,
            object_id,
            portlet_type,
            request.GET.get("slot", ""),
            request.GET.get("position", ""),
        )

    def post(self, request, object_type_id, object_id):
        """Process the add portlet form.

        An unknown slot shows the form again and creates nothing.
        """
        # Get content type to which the portlet should be added
        try:
            object_ct = ContentType.objects.get(pk=object_type_id)
            obj = object_ct.get_object_for_this_type(pk=object_id)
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

        form = mc().form(prefix="portlet", data=request.POST)
        slot_id = request.POST.get("slot", "")
        position = request.POST.get("position", "")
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
                slot_error=ModelChoiceField.default_error_messages["invalid_choice"] if slot is None else "",
            )

        pa = PortletAssignment.objects.create(slot=slot, content=obj, portlet=form.save(), position=1000)
        insert_portlet_assignment(pa, position)

        messages.success(request, _("Portlet has been added."))
        return redirect(get_portlet_management_url(obj))


class DeletePortletView(PermissionRequiredMixin, View):
    """Shows confirmation modal for GET, deletes portlet for POST."""

    permission_required = "core.manage_shop"
    template_name = "manage/portlets/delete_portlet.html"

    def get(self, request, portletassignment_id):
        """Show confirmation modal."""
        try:
            pa = PortletAssignment.objects.get(pk=portletassignment_id)
        except PortletAssignment.DoesNotExist:
            return HttpResponse("<div class='alert alert-danger'>Portlet not found.</div>")

        # Show confirmation modal
        if request.headers.get("HX-Request"):
            result = render_to_string(
                self.template_name,
                request=request,
                context={
                    "portlet": pa.portlet,
                    "portlet_assignment": pa,
                },
            )
            return HttpResponse(result)
        else:
            # Legacy JSON response for non-HTMX requests
            result = render_to_string(
                self.template_name,
                request=request,
                context={
                    "portlet": pa.portlet,
                    "portlet_assignment": pa,
                },
            )
            return HttpResponse(json.dumps({"html": result}), content_type="application/json")

    def post(self, request, portletassignment_id):
        """Actually delete the portlet."""
        try:
            pa = PortletAssignment.objects.get(pk=portletassignment_id)
        except PortletAssignment.DoesNotExist:
            messages.error(request, _("Portlet not found."))
            # We need to get the content object from somewhere, but since portlet doesn't exist,
            # we'll redirect to a general portlets page or the root page
            return redirect(reverse("lfs_manage_page_portlets", kwargs={"id": 1}))

        content_obj = pa.content
        pa.delete()
        update_portlet_positions(pa)

        # Always redirect back to the portlets page after deletion
        messages.success(request, _("Portlet has been deleted."))
        if content_obj:
            return redirect(get_portlet_management_url(content_obj))
        else:
            # Fallback if content_obj is None
            return redirect(reverse("lfs_manage_page_portlets", kwargs={"id": 1}))


class EditPortletView(PermissionRequiredMixin, View):
    """Form and logic to edit the portlet of the given portlet assignment."""

    permission_required = "core.manage_shop"
    template_name = "manage/portlets/portlet_edit.html"

    def get(self, request, portletassignment_id):
        """Display the edit portlet form."""
        try:
            pa = PortletAssignment.objects.get(pk=portletassignment_id)
        except PortletAssignment.DoesNotExist:
            if request.headers.get("HX-Request"):
                return HttpResponse("<div class='alert alert-danger'>Portlet not found.</div>")
            else:
                return HttpResponse("")

        # GET request - show the form
        slots = []
        for slot in Slot.objects.all():
            slots.append(
                {
                    "id": slot.id,
                    "name": slot.name,
                    "selected": slot.id == pa.slot.id,
                }
            )

        form = pa.portlet.form(prefix="portlet")

        return render(
            request,
            self.template_name,
            {
                "form": form,
                "portletassigment_id": pa.id,
                "slots": slots,
            },
        )

    def post(self, request, portletassignment_id):
        """Process the edit portlet form."""
        try:
            pa = PortletAssignment.objects.get(pk=portletassignment_id)
        except PortletAssignment.DoesNotExist:
            if request.headers.get("HX-Request"):
                return HttpResponse("<div class='alert alert-danger'>Portlet not found.</div>")
            else:
                return HttpResponse("")

        form = pa.portlet.form(prefix="portlet", data=request.POST)
        if form.is_valid():
            form.save()

            # Save the rest
            pa.slot_id = request.POST.get("slot")
            pa.save()

            # Always redirect to the portlets page after successful save
            messages.success(request, _("Portlet has been saved."))
            return redirect(get_portlet_management_url(pa.content))
        else:
            # Form has errors, re-render the form
            slots = []
            for slot in Slot.objects.all():
                slots.append(
                    {
                        "id": slot.id,
                        "name": slot.name,
                        "selected": slot.id == pa.slot.id,
                    }
                )

            return render(
                request,
                self.template_name,
                {
                    "form": form,
                    "portletassigment_id": pa.id,
                    "slots": slots,
                },
            )


class SortPortletsView(PermissionRequiredMixin, View):
    """Sorts portlets after drag 'n drop."""

    permission_required = "core.manage_shop"

    def post(self, request):
        """Sort portlets after drag and drop."""
        portlet_id = int(request.POST.get("portlet_id", ""))
        to_slot = int(request.POST.get("to_slot", ""))
        new_index = int(request.POST.get("new_index", ""))

        # portlet which has been dragged and dropped
        dnd_portlet = PortletAssignment.objects.get(pk=portlet_id)

        # Update the slot if it changed
        if dnd_portlet.slot_id != to_slot:
            dnd_portlet.slot_id = to_slot
            dnd_portlet.save()

        # Get all portlets in the target slot ordered by position (excluding the dragged one)
        portlets_in_slot = list(
            PortletAssignment.objects.filter(
                content_type=dnd_portlet.content_type, content_id=dnd_portlet.content_id, slot_id=to_slot
            )
            .exclude(pk=portlet_id)
            .order_by("position")
        )

        if new_index == 1:
            new_position = 10
            for portlet in portlets_in_slot:
                portlet.position += 10
                portlet.save()
        elif new_index > len(portlets_in_slot):
            if portlets_in_slot:
                new_position = portlets_in_slot[-1].position + 10
            else:
                new_position = 10
        else:
            new_position = portlets_in_slot[new_index - 1].position
            for portlet in portlets_in_slot[new_index - 1 :]:
                portlet.position += 10
                portlet.save()

        # Set the new position for the sorted portlet
        dnd_portlet.position = new_position
        dnd_portlet.save()

        # Update all positions to ensure consistency
        update_portlet_positions(dnd_portlet)

        return HttpResponse()

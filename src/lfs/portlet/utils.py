"""Helpers shared by the portlets."""

from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.template import Context
from portlets.models import Portlet, PortletAssignment, Slot

import lfs.core.utils
from lfs.catalog.models import Category

# Context variable in which `render_slot` keeps the portlets it rendered, per slot name, for the rest of the page.
RENDERED_SLOTS = "lfs_rendered_slots"


def current_category_with_children(context: Context) -> list[Category]:
    """Returns the category of the page, or the current category of its product, with all its children.

    Empty on a page without category or for a product in no category, so that a portlet limited to the current
    category shows no products there.
    """
    obj = context.get("category") or context.get("product")
    if obj is None:
        return []
    category = obj if isinstance(obj, Category) else obj.get_current_category(context.get("request"))
    if category is None:
        return []
    return [category, *category.get_all_children()]


def slot_portlets(slot: Slot, obj: models.Model, inherit: bool = True) -> list[tuple[models.Model, Portlet]]:
    """Returns the portlets the shop shows in ``slot`` for ``obj``, each with the object it is assigned to, in the
    shop's order: those inherited from the parents (``get_parent_for_portlets``) first, the farthest parent's first,
    then ``obj``'s own.

    A parent that blocks the slot passes on its own portlets but none of its parents'. ``inherit=False`` leaves out
    all inherited ones, for an ``obj`` that blocks the slot itself; the Portlets tab inherits anyway, to show what
    blocking the slot hides. A portlet assigned more than once shows only at its nearest place. The queries grow with
    the parents and the portlet types, not with the portlets.
    """
    owners = [obj]
    parent = obj
    while inherit:
        get_parent = getattr(parent, "get_parent_for_portlets", None)
        parent = get_parent() if get_parent else None
        if parent is None:
            break
        owners.append(parent)
        if slot.is_blocked(parent):
            break

    levels = []
    seen: set[Portlet] = set()
    for owner in owners:
        assignments = (
            PortletAssignment.objects.filter(
                slot=slot, content_type=ContentType.objects.get_for_model(owner), content_id=owner.id
            )
            .order_by("position")
            .prefetch_related("portlet")
        )
        level = [
            (owner, pa.portlet)
            for pa in assignments
            if pa.portlet is not None and (owner is obj or pa.portlet not in seen)
        ]
        seen.update(portlet for _, portlet in level)
        levels.append(level)
    return [item for level in reversed(levels) for item in level]


def render_slot(context: Context, slot_name: str) -> list[str]:
    """Return the HTML of the portlets of the slot ``slot_name`` for the page's category, product or page (else the
    shop), with the portlets inherited from its parents unless the slot is blocked there.

    Portlets that render nothing (such as the filter portlet on a product page) are left out, so a slot whose
    portlets all show nothing is empty. The result is kept in the context, so the slot's portlets are rendered once
    per page, however often it is asked for. Not cached across requests: nothing would delete a cached list when
    portlets are assigned, removed or blocked.
    """
    rendered = context.get(RENDERED_SLOTS)
    if rendered is None:
        rendered = {}
        context[RENDERED_SLOTS] = rendered
    if slot_name in rendered:
        return rendered[slot_name]

    instance = (
        context.get("category")
        or context.get("product")
        or context.get("page")
        or lfs.core.utils.get_default_shop(context.get("request"))
    )
    try:
        slot = Slot.objects.get(name=slot_name)
    except Slot.DoesNotExist:
        rendered[slot_name] = []
        return []

    portlets = [portlet for _, portlet in slot_portlets(slot, instance, inherit=not slot.is_blocked(instance))]
    html = [str(portlet.render(context)) for portlet in portlets]
    rendered[slot_name] = [h for h in html if h.strip()]
    return rendered[slot_name]

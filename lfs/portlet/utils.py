"""Helpers shared by the portlets."""

from django.template import Context
from portlets.models import Slot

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

    portlets = slot.get_portlets(instance)
    parent = instance
    while not slot.is_blocked(parent):
        get_parent = getattr(parent, "get_parent_for_portlets", None)
        parent = get_parent() if get_parent else None
        if parent is None:
            break
        for portlet in reversed(slot.get_portlets(parent)):
            if portlet not in portlets:
                portlets.insert(0, portlet)

    html = [str(portlet.render(context)) for portlet in portlets]
    rendered[slot_name] = [h for h in html if h.strip()]
    return rendered[slot_name]

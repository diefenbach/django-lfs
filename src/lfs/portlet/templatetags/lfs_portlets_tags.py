from django import template
from django.template import Context
from django.utils.translation import gettext_lazy as _

from portlets.models import Slot

from lfs.portlet.models.cart import CartPortlet
from lfs.portlet.models.categories import CategoriesPortlet
from lfs.portlet.models.pages import PagesPortlet
from lfs.portlet.models.recent_products import RecentProductsPortlet
from lfs.portlet.models.related_products import RelatedProductsPortlet
from lfs.portlet.models.topseller import TopsellerPortlet
from lfs.portlet.utils import render_slot

register = template.Library()


@register.inclusion_tag("portlets/portlet_slot.html", takes_context=True)
def lfs_portlet_slot(context: Context, slot_name: str) -> dict[str, list[str]]:
    """Render the portlets of the slot ``slot_name`` for the page, with those inherited from its parents; portlets
    that show nothing are left out (see ``render_slot``)."""
    return {"portlets": render_slot(context, slot_name)}


@register.simple_tag(takes_context=True)
def lfs_slots_information(context: Context) -> str:
    """Put one flag ``Slot<name>`` per slot into the context: whether the slot shows something on this page.

    A theme uses the flags to leave out a side column whose portlets all show nothing, e.g. a category's filter
    portlet on its products. The portlets rendered for this are reused by ``lfs_portlet_slot``. Renders nothing.
    """
    for slot in Slot.objects.all():
        context[f"Slot{slot.name}"] = bool(render_slot(context, slot.name))
    return ""


# Inclusion tags to render portlets. This can be used if one wants to display
# portlets without the possibility to manage them via the UI.
@register.inclusion_tag("lfs/portlets/portlet.html", takes_context=True)
def lfs_cart_portlet(context, title=None):
    """Tag to render the cart portlet."""
    if title is None:
        title = _("Cart")

    portlet = CartPortlet()
    portlet.title = title

    return {"html": portlet.render(context)}


@register.inclusion_tag("lfs/portlets/portlet.html", takes_context=True)
def lfs_categories_portlet(context, title=None, start_level=1, expand_level=1):
    """Tag to render the related products portlet."""
    if title is None:
        title = _("Categories")

    portlet = CategoriesPortlet()
    portlet.title = title
    portlet.start_level = start_level
    portlet.expand_level = expand_level

    return {"html": portlet.render(context)}


@register.inclusion_tag("lfs/portlets/portlet.html", takes_context=True)
def lfs_pages_portlet(context, title=None):
    """Tag to render the pages portlet."""
    if title is None:
        title = _("Information")

    portlet = PagesPortlet()
    portlet.title = title

    return {"html": portlet.render(context)}


@register.inclusion_tag("lfs/portlets/portlet.html", takes_context=True)
def lfs_recent_products_portlet(context, title=None):
    """Tag to render the recent products portlet."""
    if title is None:
        title = _("Recent Products")

    portlet = RecentProductsPortlet()
    portlet.title = title

    return {"html": portlet.render(context)}


@register.inclusion_tag("lfs/portlets/portlet.html", takes_context=True)
def lfs_related_products_portlet(context, title=None):
    """Tag to render the related products portlet."""
    if title is None:
        title = _("Related Products")

    portlet = RelatedProductsPortlet()
    portlet.title = title

    return {"html": portlet.render(context)}


@register.inclusion_tag("lfs/portlets/portlet.html", takes_context=True)
def lfs_topseller_portlet(context, title=None, limit=5):
    """Tag to render the related products portlet."""
    if title is None:
        title = _("Topseller")

    portlet = TopsellerPortlet()
    portlet.title = title
    portlet.limit = limit

    return {"html": portlet.render(context)}

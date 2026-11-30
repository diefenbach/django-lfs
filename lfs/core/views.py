# python imports

# django imports
from django.shortcuts import render

# lfs imports
from django.views.generic import TemplateView
from lfs.caching.utils import lfs_get_object_or_404
from lfs.core.models import Shop

# Load logger
import logging

logger = logging.getLogger(__name__)


def shop_view(request, template_name="lfs/shop/shop.html"):
    """Displays the shop."""
    # TODO: this is not necessary here as we have context processor that sets 'SHOP' variable
    #       this should be removed at some point but is here for backward compatibility
    shop = lfs_get_object_or_404(Shop, pk=1)
    return render(
        request,
        template_name,
        context={
            "shop": shop,
        },
    )


class TextTemplateView(TemplateView):
    def render_to_response(self, context, **kwargs):
        return super(TextTemplateView, self).render_to_response(context, content_type="text/plain", **kwargs)

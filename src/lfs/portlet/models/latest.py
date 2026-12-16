# django imports
from django import forms
from django.db import models
from django.template.loader import render_to_string
from django.utils.translation import gettext_lazy as _, pgettext_lazy

# portlets imports
from lfs.catalog.settings import VARIANT
from portlets.models import Portlet

# lfs imports
from lfs.catalog.models import Product
from lfs.portlet.utils import current_category_with_children


class LatestPortlet(Portlet):
    """A portlet for displaying featured products."""

    class Meta:
        app_label = "portlet"

    name = pgettext_lazy("manage", "Latest products")

    limit = models.IntegerField(_("Limit"), default=5)
    current_category = models.BooleanField(_("Use current category"), default=False)
    slideshow = models.BooleanField(_("Slideshow"), default=False)

    @property
    def rendered_title(self):
        return self.title or self.name

    def render(self, context):
        """Renders the portlet as html."""
        request = context.get("request")

        latest_products = []
        products = Product.objects.filter(Product.active_q()).exclude(sub_type=VARIANT).prefetch_related("images")
        if self.current_category:
            products = products.filter(categories__in=current_category_with_children(context)).distinct()
        products = products.order_by("-creation_date")[: self.limit]

        for product in products:
            if product.is_product_with_variants() and product.has_variants():
                latest_products.append(product.get_default_variant())
            else:
                latest_products.append(product)

        return render_to_string(
            "lfs/portlets/latest.html",
            request=request,
            context={"title": self.rendered_title, "slideshow": self.slideshow, "products": latest_products},
        )

    def form(self, **kwargs):
        """ """
        return LatestForm(instance=self, **kwargs)

    def __str__(self):
        return "%s" % self.id


class LatestForm(forms.ModelForm):
    """ """

    class Meta:
        model = LatestPortlet
        exclude = ()
        labels = {
            "title": pgettext_lazy("manage", "Title"),
            "limit": pgettext_lazy("manage", "Limit"),
            "current_category": pgettext_lazy("manage", "Use current category"),
            "slideshow": pgettext_lazy("manage", "Slideshow"),
        }

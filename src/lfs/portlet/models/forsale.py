from django import forms
from django.db import models
from django.template.loader import render_to_string
from django.utils.translation import gettext_lazy as _, pgettext_lazy

from portlets.models import Portlet

from lfs.catalog.models import Product
from lfs.portlet.utils import current_category_with_children


class ForsalePortlet(Portlet):
    """A portlet for displaying for sale products."""

    class Meta:
        app_label = "portlet"

    name = pgettext_lazy("manage", "For sale")

    limit = models.IntegerField(_("Limit"), default=5)
    current_category = models.BooleanField(_("Use current category"), default=False)
    slideshow = models.BooleanField(_("Slideshow"), default=False)

    @property
    def rendered_title(self):
        return self.title or self.name

    def render(self, context):
        """Renders the portlet as html."""
        request = context.get("request")

        products = Product.objects.filter(Product.active_q(), for_sale=True).prefetch_related("images")
        if self.current_category:
            products = products.filter(categories__in=current_category_with_children(context)).distinct()
        products = products[: self.limit]

        return render_to_string(
            "lfs/portlets/forsale.html",
            request=request,
            context={
                "title": self.rendered_title,
                "slideshow": self.slideshow,
                "products": products,
                "MEDIA_URL": context.get("MEDIA_URL"),
            },
        )

    def form(self, **kwargs):
        """ """
        return ForsaleForm(instance=self, **kwargs)

    def __str__(self):
        return "%s" % self.id


class ForsaleForm(forms.ModelForm):
    """ """

    class Meta:
        model = ForsalePortlet
        exclude = ()
        labels = {
            "title": pgettext_lazy("manage", "Title"),
            "limit": pgettext_lazy("manage", "Limit"),
            "current_category": pgettext_lazy("manage", "Use current category"),
            "slideshow": pgettext_lazy("manage", "Slideshow"),
        }

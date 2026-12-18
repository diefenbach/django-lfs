# django imports
from django import forms
from django.db import models
from django.template.loader import render_to_string
from django.utils.translation import gettext_lazy as _, pgettext_lazy

# portlets imports
from portlets.models import Portlet

# lfs imports
from lfs.marketing.models import FeaturedProduct
from lfs.portlet.utils import current_category_with_children


class FeaturedPortlet(Portlet):
    """A portlet for displaying featured products."""

    class Meta:
        app_label = "portlet"

    name = pgettext_lazy("manage", "Featured products")

    limit = models.IntegerField(_("Limit"), default=5)
    current_category = models.BooleanField(_("Use current category"), default=False)
    slideshow = models.BooleanField(_("Slideshow"), default=False)

    @property
    def rendered_title(self):
        return self.title or self.name

    def render(self, context):
        """Renders the portlet as html."""
        request = context.get("request")

        featured = FeaturedProduct.objects.select_related("product").prefetch_related("product__images")
        if self.current_category:
            featured = featured.filter(product__categories__in=current_category_with_children(context)).distinct()
        products = [x.product for x in featured if x.product.is_active()][: self.limit]

        return render_to_string(
            "lfs/portlets/featured.html",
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
        return FeaturedForm(instance=self, **kwargs)

    def __str__(self):
        return "%s" % self.id


class FeaturedForm(forms.ModelForm):
    """ """

    class Meta:
        model = FeaturedPortlet
        exclude = ()
        labels = {
            "title": pgettext_lazy("manage", "Title"),
            "limit": pgettext_lazy("manage", "Limit"),
            "current_category": pgettext_lazy("manage", "Use current category"),
            "slideshow": pgettext_lazy("manage", "Slideshow"),
        }

# django imports
from django import forms
from django.contrib.contenttypes.models import ContentType
from django.template.loader import render_to_string

# portlets imports
from portlets.models import Portlet

# lfs imports
from lfs.catalog.models import Product
from lfs.caching.utils import lfs_get_object
from lfs.settings import lfs_setting


class RecentProductsPortlet(Portlet):
    """Portlet to display recent visited products."""

    class Meta:
        app_label = "portlet"

    def __str__(self):
        return "%s" % self.id

    def render(self, context):
        """Renders the portlet as html."""
        object = context.get("product")
        slug_not_to_display = ""
        limit = lfs_setting("LFS_RECENT_PRODUCTS_LIMIT")
        if object:
            ctype = ContentType.objects.get_for_model(object)
            if ctype.name == "product":
                slug_not_to_display = object.slug
                limit = lfs_setting("LFS_RECENT_PRODUCTS_LIMIT") + 1

        request = context.get("request")

        products = []
        for slug in request.session.get("RECENT_PRODUCTS", [])[:limit]:
            if slug == slug_not_to_display:
                continue
            product = lfs_get_object(Product, slug=slug)
            # A product deleted or deactivated since the visit is left out.
            if product is None or not product.is_active():
                continue
            if product.is_product_with_variants() and product.has_variants():
                product = product.get_default_variant()
            products.append(product)

        return render_to_string(
            "lfs/portlets/recent_products.html",
            request=request,
            context={
                "title": self.title,
                "products": products,
            },
        )

    def form(self, **kwargs):
        return RecentProductsForm(instance=self, **kwargs)


class RecentProductsForm(forms.ModelForm):
    """Form for the RecentProductsPortlet."""

    class Meta:
        model = RecentProductsPortlet
        exclude = ()

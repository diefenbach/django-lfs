# django imports
from django import forms
from django.contrib.contenttypes.models import ContentType
from django.template.loader import render_to_string
from django.utils.translation import pgettext_lazy

# portlets imports
from portlets.models import Portlet

# lfs imports
from lfs.catalog.models import Product
from lfs.settings import lfs_setting


class RecentProductsPortlet(Portlet):
    """Portlet to display recent visited products."""

    # The name of the portlet type in the management (lfs.manage.portlets.views.portlet_type_name).
    name = pgettext_lazy("manage", "Recent products")

    class Meta:
        app_label = "portlet"

    def __str__(self):
        return "%s" % self.id

    def render(self, context):
        """Renders the portlet as html."""
        current_product = context.get("product")
        slug_not_to_display = ""
        limit = lfs_setting("LFS_RECENT_PRODUCTS_LIMIT")
        if current_product:
            ctype = ContentType.objects.get_for_model(current_product)
            if ctype.model == "product":
                slug_not_to_display = current_product.slug
                limit = lfs_setting("LFS_RECENT_PRODUCTS_LIMIT") + 1

        request = context.get("request")

        slugs = [slug for slug in request.session.get("RECENT_PRODUCTS", [])[:limit] if slug != slug_not_to_display]
        # One query for all products with their images, so the rows cost no query each.
        by_slug = {
            product.slug: product for product in Product.objects.filter(slug__in=slugs).prefetch_related("images")
        }
        products = []
        for slug in slugs:
            product = by_slug.get(slug)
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
        labels = {"title": pgettext_lazy("manage", "Title")}

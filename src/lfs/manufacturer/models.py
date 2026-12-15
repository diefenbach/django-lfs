from django.urls import reverse
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ObjectDoesNotExist
from django.conf import settings
from django.core.cache import cache

from lfs.core.fields.thumbs import ImageWithThumbsField


class Manufacturer(models.Model):
    """The manufacturer is the unique creator of a product."""

    name = models.CharField(_("Name"), max_length=50)
    slug = models.SlugField(_("Slug"), unique=True)

    short_description = models.TextField(_("Short description"), blank=True)
    description = models.TextField(_("Description"), blank=True)
    image = ImageWithThumbsField(
        _("Image"), upload_to="images", blank=True, null=True, sizes=((60, 60), (100, 100), (200, 200), (400, 400))
    )
    position = models.IntegerField(_("Position"), default=1000)

    active_formats = models.BooleanField(_("Active formats"), default=False)

    product_rows = models.IntegerField(_("Product rows"), default=3)
    product_cols = models.IntegerField(_("Product cols"), default=3)

    meta_title = models.CharField(_("Meta title"), blank=True, max_length=100, default="<name>")
    meta_keywords = models.TextField(_("Meta keywords"), blank=True)
    meta_description = models.TextField(_("Meta description"), blank=True)

    class Meta:
        ordering = ("name",)
        verbose_name = _("Manufacturer")
        verbose_name_plural = _("Manufacturers")
        app_label = "manufacturer"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        """Returns the absolute url of the manufacturer"""
        return reverse("lfs_manufacturer", kwargs={"slug": self.slug})

    def get_format_info(self):
        """Returns format information."""
        if self.active_formats is True:
            return {"product_cols": self.product_cols, "product_rows": self.product_rows}
        else:
            try:
                # TODO: Use cache here. Maybe we need a lfs_get_object,
                # which raise a ObjectDoesNotExist if the object does not
                # exist
                from lfs.core.models import Shop

                shop = Shop.objects.get(pk=1)
            except ObjectDoesNotExist:
                return {"product_cols": 3, "product_rows": 3}
            else:
                return {"product_cols": shop.product_cols, "product_rows": shop.product_rows}

    def get_meta_title(self):
        """Returns the meta title of the manufacturer; the name when the meta title is empty."""
        mt = self.meta_title.replace("<name>", self.name)
        return mt or self.name

    def get_meta_keywords(self):
        """Returns the meta keywords of the catgory."""
        mk = self.meta_keywords.replace("<name>", self.name)
        mk = mk.replace("<short-description>", self.short_description)
        return mk

    def get_meta_description(self):
        """Returns the meta description of the product."""
        md = self.meta_description.replace("<name>", self.name)
        md = md.replace("<short-description>", self.short_description)
        return md

    def get_image(self):
        """Returns the image of the category if it has none it inherits that
        from the parent category.
        """
        if self.image:
            return self.image
        return None

    def get_all_products(self):
        """Returns all products for manufacturer"""
        from lfs.catalog.settings import VARIANT

        cache_key = "%s-manufacturer-all-products-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, self.id)
        products = cache.get(cache_key)
        if products is not None:
            return products

        from lfs.catalog.models import Product

        products = self.products.filter(Product.active_q()).exclude(sub_type=VARIANT).distinct()

        cache.set(cache_key, products)
        return products

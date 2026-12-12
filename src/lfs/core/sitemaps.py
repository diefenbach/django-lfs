from typing import Any

from django.contrib.sitemaps import Sitemap
from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse
from django.utils import timezone

from lfs.catalog.models import Category
from lfs.catalog.models import Product
from lfs.catalog.settings import VARIANT
from lfs.core.models import Shop
from lfs.core.utils import import_symbol
from lfs.manufacturer.models import Manufacturer
from lfs.page.models import Page
from lfs.settings import lfs_setting


class _SectionSitemap(Sitemap):
    """A sitemap whose change frequency, priority and protocol come from its ``section`` of LFS_SITEMAPS.

    They are read when the sitemap is rendered, not when this module is imported, so ``override_settings`` applies.
    A subclass may still set them as plain class attributes.
    """

    section = ""
    default_changefreq = "weekly"

    def _option(self, name: str, default: Any) -> Any:
        return lfs_setting("LFS_SITEMAPS").get(self.section, {}).get(name, default)

    @property
    def changefreq(self) -> str:
        """How often the pages change, for search engines."""
        return self._option("changefreq", self.default_changefreq)

    @property
    def priority(self) -> float:
        """The pages' priority relative to the shop's other pages, for search engines."""
        return self._option("priority", 0.5)

    @property
    def protocol(self) -> str | None:
        """The protocol of the pages' URLs; None uses the protocol of the request."""
        return self._option("protocol", None)


class ProductSitemap(_SectionSitemap):
    """Google's XML sitemap for products."""

    section = "product"

    def items(self):
        return Product.objects.filter(Product.active_q()).exclude(sub_type=2)

    def lastmod(self, obj):
        """The product's last change, so that search engines fetch it again after an edit."""
        return obj.modification_date


class CategorySitemap(_SectionSitemap):
    """Google's XML sitemap for products."""

    section = "category"

    def items(self):
        return Category.objects.all()

    def lastmod(self, obj):
        return timezone.now()


class PageSitemap(_SectionSitemap):
    """Google's XML sitemap for pages."""

    section = "page"

    def items(self):
        return Page.objects.filter(active=True).exclude(slug="")

    def lastmod(self, obj):
        return timezone.now()


class ShopSitemap(_SectionSitemap):
    """Google's XML sitemap for the shop."""

    section = "shop"

    def items(self):
        return Shop.objects.all()

    def lastmod(self, obj):
        return timezone.now()

    def location(self, obj):
        return "/"


class ManufacturerSitemap(_SectionSitemap):
    """Google's XML sitemap for manufacturers that have active products.

    A manufacturer without them has an empty page, which should not be offered for search results.
    No lastmod: manufacturers have no modification date, and Google uses lastmod only if it is accurate.
    """

    section = "manufacturer"

    def items(self):
        # The products a manufacturer page shows (Manufacturer.get_all_products).
        shown = Product.objects.filter(Product.active_q()).exclude(sub_type=VARIANT)
        return Manufacturer.objects.filter(products__in=shown).distinct()


class ViewSitemap(_SectionSitemap):
    """Google's XML sitemap for shop views without a model: the manufacturer list and the contact form."""

    section = "view"
    default_changefreq = "monthly"

    def items(self):
        return ["lfs_manufacturers", "lfs_contact_form"]

    def location(self, obj):
        return reverse(obj)


# The sitemaps of /sitemap.xml by their name there, each with its section of LFS_SITEMAPS and its default class.
_SITEMAPS: dict[str, tuple[str, type[Sitemap]]] = {
    "products": ("product", ProductSitemap),
    "categories": ("category", CategorySitemap),
    "pages": ("page", PageSitemap),
    "shop": ("shop", ShopSitemap),
    "manufacturers": ("manufacturer", ManufacturerSitemap),
    "views": ("view", ViewSitemap),
}


def configured_sitemaps() -> dict[str, type[Sitemap]]:
    """Return the sitemap classes of /sitemap.xml by name: the ``sitemap`` of each section of LFS_SITEMAPS, or LFS's
    default class for a section without one.

    Raises ImproperlyConfigured, naming the setting, when a configured class cannot be imported; falling back to the
    default would hide the mistake.
    """
    sitemaps = {}
    for name, (section, default) in _SITEMAPS.items():
        path = lfs_setting("LFS_SITEMAPS").get(section, {}).get("sitemap")
        if path is None:
            sitemaps[name] = default
            continue
        try:
            sitemaps[name] = import_symbol(path)
        except (ImportError, AttributeError, ValueError) as error:
            raise ImproperlyConfigured(
                f'LFS_SITEMAPS["{section}"]["sitemap"] is {path!r}, which cannot be imported: {error}'
            ) from error
    return sitemaps

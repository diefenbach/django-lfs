"""Where the images of the library are shown in texts: the text editors insert an image as an ``<img>`` with the URL of
its file or of one of its sizes (``images/beach.png``, ``images/beach.200x200.png``), absolute or relative. Deleting
such an image leaves a broken image in the shop, so the delete dialog names the texts that show it.
"""

import os
import re
from collections.abc import Callable, Iterable
from functools import reduce
from operator import or_
from typing import TypedDict
from urllib.parse import quote

from django.db.models import Model, Q
from django.utils.translation import npgettext, pgettext

from lfs.catalog.models import Category, DeliveryTime, Image, Product, StaticBlock
from lfs.core.models import Shop
from lfs.customer_tax.models import CustomerTax
from lfs.manufacturer.models import Manufacturer
from lfs.page.models import Page
from lfs.payment.models import PaymentMethod
from lfs.portlet.models import TextPortlet
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax


class ImageUsage(TypedDict):
    """The texts of one kind that show some of the images: e.g. kind "pages", count 2, label "2 pages"."""

    kind: str
    count: int
    label: str


# The texts written with the text editor (shared.js, TEXT_EDITOR_FIELDS): the kind, the model, its fields and the label
# of a number of them.
TEXTS: list[tuple[str, type[Model], tuple[str, ...], Callable[[int], str]]] = [
    ("pages", Page, ("short_text", "body"), lambda n: npgettext("manage", "%(count)d page", "%(count)d pages", n)),
    (
        "static_blocks",
        StaticBlock,
        ("html",),
        lambda n: npgettext("manage", "%(count)d static block", "%(count)d static blocks", n),
    ),
    (
        "products",
        Product,
        ("short_description", "description"),
        lambda n: npgettext("manage", "%(count)d product", "%(count)d products", n),
    ),
    (
        "categories",
        Category,
        ("short_description", "description"),
        lambda n: npgettext("manage", "%(count)d category", "%(count)d categories", n),
    ),
    (
        "manufacturers",
        Manufacturer,
        ("short_description", "description"),
        lambda n: npgettext("manage", "%(count)d manufacturer", "%(count)d manufacturers", n),
    ),
    (
        "text_portlets",
        TextPortlet,
        ("text",),
        lambda n: npgettext("manage", "%(count)d text portlet", "%(count)d text portlets", n),
    ),
    (
        "payment_methods",
        PaymentMethod,
        ("description",),
        lambda n: npgettext("manage", "%(count)d payment method", "%(count)d payment methods", n),
    ),
    (
        "shipping_methods",
        ShippingMethod,
        ("description",),
        lambda n: npgettext("manage", "%(count)d shipping method", "%(count)d shipping methods", n),
    ),
    (
        "delivery_times",
        DeliveryTime,
        ("description",),
        lambda n: npgettext("manage", "%(count)d delivery time", "%(count)d delivery times", n),
    ),
    (
        "product_taxes",
        Tax,
        ("description",),
        lambda n: npgettext("manage", "%(count)d product tax", "%(count)d product taxes", n),
    ),
    (
        "customer_taxes",
        CustomerTax,
        ("description",),
        lambda n: npgettext("manage", "%(count)d customer tax", "%(count)d customer taxes", n),
    ),
    ("shop", Shop, ("description",), lambda n: pgettext("manage", "Shop settings")),
]


def _file_stems(images: Iterable[Image]) -> dict[str, str]:
    """Return the stems of the images' files as they appear in URLs (``images/beach``, URL-encoded too), each with
    the extension of its file."""
    stems = {}
    for image in images:
        if not image.image.name:
            continue
        stem, extension = os.path.splitext(image.image.name)
        for variant in {stem, quote(stem)}:
            stems[variant] = extension
    return stems


def image_usages(images: Iterable[Image]) -> list[ImageUsage]:
    """Return the kinds of texts that show any of the images, each with the number of its texts that do, in the order
    of TEXTS; an empty list if no text shows them."""
    stems = _file_stems(images)
    if not stems:
        return []
    # A file and its sizes, not a file whose name only starts the same (images/beach_a1b2.png) or lies in another
    # folder (myimages/beach.png).
    pattern = re.compile(
        "|".join(
            rf"(?<![\w.%-]){re.escape(stem)}(?:\.\d+x\d+)?{re.escape(extension)}(?![\w-])"
            for stem, extension in stems.items()
        )
    )
    usages: list[ImageUsage] = []
    for kind, model, fields, label in TEXTS:
        candidates = model.objects.filter(
            reduce(or_, (Q(**{f"{field}__contains": stem}) for field in fields for stem in stems))
        ).values_list(*fields)
        count = sum(1 for texts in candidates if any(pattern.search(text or "") for text in texts))
        if count:
            usages.append({"kind": kind, "count": count, "label": label(count) % {"count": count}})
    return usages

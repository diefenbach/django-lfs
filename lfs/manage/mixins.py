"""
Management view mixins for common functionality.
"""

from typing import Any, Optional
from urllib.parse import urlencode, urlsplit

from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import Resolver404, resolve, reverse
from django.utils.functional import cached_property
from django.utils.http import url_has_allowed_host_and_scheme

from lfs.catalog.models import Product


class DirectDeleteMixin:
    """
    Mixin for a DeleteView whose confirmation is a modal: it deletes on POST from that modal and refuses every other
    method with 405. A GET never deletes, so a link or an image cannot delete anything.

    On POST, Django's DeleteView calls ``form_valid()``, not ``delete()``; work that belongs to a deletion goes into
    ``form_valid()``.
    """

    http_method_names = ["post"]


class HtmxRedirectMixin:
    """
    Mixin for a form view whose form sits in an htmx modal and posts into it: on success, it answers an htmx request
    with an HX-Redirect header instead of a plain redirect, which htmx would follow and render inside the modal. The
    browser then loads the target as a full page, where the success message shows. A request without htmx keeps the
    plain redirect.
    """

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Handle the form, then turn a redirect into HX-Redirect for htmx requests."""
        response = super().post(request, *args, **kwargs)
        if request.headers.get("HX-Request") and isinstance(response, HttpResponseRedirect):
            return HttpResponse(headers={"HX-Redirect": response.url})
        return response


class BackToProductMixin:
    """
    Mixin for the property and property group pages, which a product's Properties tab links to with
    ``?next=<the tab's URL>``. If ``next`` is a safe local URL of a product's Properties tab, the page links back to
    that product (``back_to_product``), and the tabs and the redirects after saving keep ``next`` (``with_next()``).
    Any other ``next`` (another host, ``//host``, ``javascript:``, another page, an unknown product) is ignored. The
    link and the kept ``next`` are built from the product, never copied from the request.
    """

    request: HttpRequest

    @cached_property
    def back_to_product(self) -> Optional[Product]:
        """Return the product whose Properties tab ``next`` points to, or None."""
        next_url = self.request.GET.get("next", "")
        if not url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={self.request.get_host()}, require_https=self.request.is_secure()
        ):
            return None
        try:
            match = resolve(urlsplit(next_url).path)
        except Resolver404:
            return None
        if match.url_name != "lfs_manage_product_properties":
            return None
        return Product.objects.filter(pk=match.kwargs["id"]).first()

    def with_next(self, url: str) -> str:
        """Return ``url`` with ``next`` pointing to the Properties tab of ``back_to_product``; unchanged without one."""
        if self.back_to_product is None:
            return url
        next_url = reverse("lfs_manage_product_properties", kwargs={"id": self.back_to_product.pk})
        return url + ("&" if "?" in url else "?") + urlencode({"next": next_url})

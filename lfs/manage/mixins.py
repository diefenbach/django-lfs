"""
Management view mixins for common functionality.
"""

from typing import Any

from django.http import HttpRequest, HttpResponse, HttpResponseRedirect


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

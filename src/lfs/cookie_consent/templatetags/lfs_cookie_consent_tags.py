"""Template tags of the cookie consent banner: ``{% cookie_banner %}``, ``{% cookie_modal %}`` and
``{% cookie_consent_needed %}``.

The library keeps the name of the former add-on lfs-cookie-consent, so templates that load it keep working.
"""

from django import template
from django.http import HttpRequest
from django.template.context import Context
from django.template.loader import render_to_string
from django.utils.html import json_script
from django.utils.safestring import SafeString, mark_safe

from lfs.cookie_consent.consent import consent_needed, providers_by_category

register = template.Library()


def _render_once(context: Context, template_name: str) -> SafeString:
    """Render ``template_name`` when the shop needs consent, and only once per request.

    The default theme renders the banner and the dialog itself; a shop template that still adds them, as
    lfs-cookie-consent asked for, must not show them a second time.
    """
    if not consent_needed():
        return mark_safe("")
    request: HttpRequest | None = context.get("request")
    if request is not None:
        rendered: set[str] = request.__dict__.setdefault("_lfs_cookie_consent_rendered", set())
        if template_name in rendered:
            return mark_safe("")
        rendered.add(template_name)
    return mark_safe(  # noqa: S308 - a rendered (escaped) template
        render_to_string(template_name, {"providers": providers_by_category()}, request=request)
    )


@register.simple_tag(takes_context=True)
def cookie_banner(context: Context) -> SafeString:
    """Render the cookie banner, when something needs consent.

    After the banner comes the list of offered categories (``<script id="lcc-categories">``), which "Accept all"
    accepts. The tag renders it, not the template, so it is there also when a shop overrides the banner or the dialog.
    """
    banner = _render_once(context, "lfs_cookie_consent/cookie_banner.html")
    if not banner:
        return banner
    return banner + json_script(list(providers_by_category()), "lcc-categories")


@register.simple_tag(takes_context=True)
def cookie_modal(context: Context) -> SafeString:
    """Render the cookie settings dialog, when something needs consent."""
    return _render_once(context, "lfs_cookie_consent/cookie_modal.html")


@register.simple_tag
def cookie_consent_needed() -> bool:
    """Return whether the shop asks for consent, for a theme's stylesheet, script and "Cookie settings" link:
    ``{% cookie_consent_needed as consent_needed %}``."""
    return consent_needed()

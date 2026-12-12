"""Context processor that gives every template the shop, the cart, and LFS settings."""

# lfs imports
from lfs.cart.utils import get_cart
from lfs.checkout.settings import CHECKOUT_TYPE_ANON
from lfs.core.utils import get_default_shop
from django.http import HttpRequest
from django.urls import reverse
from django.utils.translation import get_language
from lfs.settings import DEFAULTS, lfs_setting


def _docs_url() -> str:
    """Return LFS_DOCS; the public docs in their German build (/de/) when the active language is German."""
    docs = lfs_setting("LFS_DOCS")
    if docs == DEFAULTS["LFS_DOCS"] and (get_language() or "").startswith("de"):
        return docs + "de/"
    return docs


def main(request: HttpRequest) -> dict[str, object]:
    """Add the shop, the cart, LFS_DOCS and the switches of the footer's GitHub links to every template context, and the
    canonical URL on some shop pages."""
    shop = get_default_shop(request)
    cart = get_cart(request)
    context = {
        "SHOP": shop,
        "CART": cart,
        "ANON_ONLY": shop.checkout_type == CHECKOUT_TYPE_ANON,
        "LFS_DOCS": _docs_url(),
        "LFS_SHOW_GITHUB_STAR": lfs_setting("LFS_SHOW_GITHUB_STAR"),
        "LFS_SHOW_BUG_REPORT_LINK": lfs_setting("LFS_SHOW_BUG_REPORT_LINK"),
    }
    match = request.resolver_match
    if match and match.url_name in {"lfs_shop_view", "lfs_page_view", "lfs_pages", "lfs_contact_form"}:
        context["canonical_url"] = request.build_absolute_uri(reverse(match.view_name, kwargs=match.kwargs))
    return context

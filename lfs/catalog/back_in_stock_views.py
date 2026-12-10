"""Subscribe, confirm and cancel: the customer's side of the back-in-stock notifications.

The form on a product that is not deliverable posts to ``subscribe``; the confirmation mail links to ``confirm``,
the confirmation mail and the confirmation page to ``unsubscribe``. Both links open a page whose button acts. The
mail that the product is deliverable again is sent by
``lfs.catalog.listeners.notify_back_in_stock``.
"""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

import lfs.core.utils
from lfs.catalog.models import BackInStockSubscription, Product
from lfs.mail.utils import send_back_in_stock_already_subscribed_mail, send_back_in_stock_confirmation_mail


def _answer(request: HttpRequest, product: Product | None, message: str, ok: bool) -> HttpResponse:
    """JSON for the theme's script (it asks for ``application/json``); without JavaScript a redirect back to the
    product page (or the home page) with ``message`` as a Django message."""
    if "application/json" in request.headers.get("Accept", ""):
        return JsonResponse({"ok": ok, "message": message}, status=200 if ok else 400)
    (messages.success if ok else messages.error)(request, message)
    return HttpResponseRedirect(product.get_absolute_url() if product else "/")


def _product(product_id: str) -> Product | None:
    """The active product of the posted id, or None for a missing, malformed or unknown id."""
    if not product_id.isdigit():
        return None
    product = Product.objects.filter(pk=int(product_id)).first()
    return product if product is not None and product.is_active() else None


@require_POST
def subscribe(request: HttpRequest) -> HttpResponse:
    """Creates (or reuses) the subscription of the posted product and e-mail address and sends the confirmation mail.

    Fields: ``back_in_stock_product_id`` and ``back_in_stock_email``. Refused while the shop's back-in-stock
    notifications are off, and for an unknown, inactive or deliverable product. The answer is the same whether the
    address was subscribed before or not: an unconfirmed subscription gets the confirmation mail (again), a
    confirmed one a mail that it is on the list already, and a notified one starts over (unconfirmed, new token) with
    a new confirmation mail.
    """
    if not lfs.core.utils.get_default_shop(request).back_in_stock_notifications:
        return _answer(request, None, _("Back-in-stock notifications are not available."), ok=False)
    product = _product(request.POST.get("back_in_stock_product_id", ""))
    if product is None:
        return _answer(request, None, _("The product does not exist."), ok=False)
    email = request.POST.get("back_in_stock_email", "").strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        return _answer(request, product, _("Please enter a valid e-mail address."), ok=False)
    if product.is_deliverable():
        return _answer(request, product, _("This product is deliverable."), ok=False)

    subscription, _created = BackInStockSubscription.objects.get_or_create(product=product, email=email)
    base_url = request.build_absolute_uri("/").rstrip("/")
    if subscription.notified is not None:
        subscription.start_over()
    if subscription.confirmed is None:
        send_back_in_stock_confirmation_mail(subscription, base_url)
    else:
        send_back_in_stock_already_subscribed_mail(subscription, base_url)
    return _answer(
        request,
        product,
        _("Please check your inbox. We have sent you an e-mail about the notification."),
        ok=True,
    )


@require_http_methods(["GET", "POST"])
def confirm(request: HttpRequest, token: str) -> HttpResponse:
    """The page of the confirmation mail's link; 404 for an unknown token.

    A GET only shows the page with its button, so a mail scanner that opens the link confirms nothing; the button's
    POST confirms the subscription (a second time keeps the first date) and thanks the customer.
    """
    subscription = get_object_or_404(BackInStockSubscription.objects.select_related("product"), token=token)
    if request.method == "GET":
        return render(request, "lfs/catalog/back_in_stock/confirm.html", {"subscription": subscription})
    if subscription.confirmed is None:
        subscription.confirmed = timezone.now()
        subscription.save(update_fields=["confirmed"])
    return render(request, "lfs/catalog/back_in_stock/confirmed.html", {"subscription": subscription})


@require_http_methods(["GET", "POST"])
def unsubscribe(request: HttpRequest, token: str) -> HttpResponse:
    """The page of the cancel link of the mails and the confirmation page.

    A GET only shows the page with its button, so a mail scanner that opens the link deletes nothing; the button's
    POST deletes the subscription. Both pages look the same for an unknown token: the subscription may be gone
    already, and the page must not tell whether an address is subscribed.
    """
    if request.method == "GET":
        return render(request, "lfs/catalog/back_in_stock/unsubscribe.html", {"token": token})
    subscription = BackInStockSubscription.objects.select_related("product").filter(token=token).first()
    product = subscription.product if subscription else None
    if subscription:
        subscription.delete()
    return render(request, "lfs/catalog/back_in_stock/unsubscribed.html", {"product": product})

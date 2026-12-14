# django imports
from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.core.cache import cache
from django.db import transaction
from django.urls import reverse

# lfs imports
from lfs.cart.models import Cart

# Load logger
import logging
from lfs.catalog.models import Category
from lfs.catalog.utils import tracking_category
from lfs.core.money import sum_money
from lfs.manufacturer.models import Manufacturer

logger = logging.getLogger(__name__)


def cart_items_to_tracking_snapshot(request, cart_items) -> dict | None:
    """
    Build a tracker-neutral cart snapshot for analytics adapters (e.g. lfs_gtm).
    """
    if not cart_items:
        return None

    line_items = []
    for cart_item in cart_items:
        line_items.append(
            {
                "sku": cart_item.product.get_sku(),
                "name": cart_item.product.get_name(),
                "category": tracking_category(cart_item.product),
                "price": float(cart_item.get_product_price_gross(request)),
                "quantity": float(cart_item.amount),
            }
        )
    # Analytics expect numbers; the value is the sum of the rounded lines, as the cart shows it.
    return {
        "currency": "EUR",
        "value": float(sum_money(cart_item.get_price_gross(request) for cart_item in cart_items)),
        "line_items": line_items,
    }


def lock_cart(cart: Cart) -> Cart | None:
    """Lock the row of ``cart`` until the current transaction ends and return the cart read again, or None if it has
    been deleted meanwhile (by an order placed from it).

    ``lfs.order.utils.add_order`` and everything that changes the items of a cart or its voucher take this lock
    first, inside a transaction (``transaction.atomic``): a change from another tab then waits until the order is
    placed, so the order's total, items, discounts, voucher and shipping see the same cart (#201). Databases without
    row locks (SQLite) ignore it.
    """
    return Cart.objects.select_for_update().filter(pk=cart.pk).first()


def get_or_create_cart(request):
    """
    Returns the cart of the current user. If no cart exists yet it creates a
    new one first.
    """
    cart = get_cart(request)
    if cart is None:
        cart = create_cart(request)

    return cart


def create_cart(request):
    """
    Creates a cart for the current session and/or user.
    """
    if request.session.session_key is None:
        request.session.save()

    cart = Cart(session=request.session.session_key)
    if request.user.is_authenticated:
        cart.user = request.user

    cart.save()
    return cart


def get_cart(request):
    """
    Returns the cart of the current shop customer. if the customer has no cart
    yet it returns None.
    """
    session_key = request.session.session_key
    user = request.user

    if user.is_authenticated:
        try:
            cache_key = "%s-cart-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, user.pk)
            cart = cache.get(cache_key)
            if cart is None:
                try:
                    cart = Cart.objects.get(user=user)
                except Cart.MultipleObjectsReturned:
                    carts = Cart.objects.filter(user=user)
                    cart = carts[0]
                    carts.exclude(pk=cart.pk).delete()
                cache.set(cache_key, cart)
            return cart
        except ObjectDoesNotExist:
            return None
    else:
        try:
            cache_key = "%s-cart-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, session_key)
            cart = cache.get(cache_key)
            if cart is None:
                try:
                    cart = Cart.objects.get(session=session_key)
                except Cart.MultipleObjectsReturned:
                    carts = Cart.objects.filter(session=session_key)
                    cart = carts[0]
                    carts.exclude(pk=cart.pk).delete()
                cache.set(cache_key, cart)
            return cart
        except ObjectDoesNotExist:
            return None


def get_go_on_shopping_url(request):
    """
    Calculates the go on shopping url based on the last visited category or last visited manufacturer
    """
    # visiting category clears last_manufacturer so manufacturer has higher priority
    lm_id = request.session.get("last_manufacturer")
    if lm_id:
        obj = Manufacturer.objects.filter(id=lm_id).first()
    else:
        lc_id = request.session.get("last_category")
        obj = Category.objects.filter(id=lc_id).first()

    if obj:
        return obj.get_absolute_url()
    else:
        return reverse("lfs_shop_view")


def update_cart_after_login(request):
    """
    Updates the cart after login.

    1. if there is no session cart, nothing has to be done.
    2. if there is a session cart and no user cart we assign the session cart
       to the current user.
    3. if there is a session cart and a user cart we add the session cart items
       to the user cart.
    """
    anonymous_session_key = request.session.get("anonymous_session_key")
    # 1.
    if not anonymous_session_key:
        return

    try:
        session_cart = Cart.objects.get(session=anonymous_session_key)
    except Cart.DoesNotExist:
        return

    try:
        user_cart = Cart.objects.get(user=request.user)
    except ObjectDoesNotExist:
        # 2.
        session_cart.user = request.user
        session_cart.save()
    else:
        # 3. Like every change of the cart's items, with the cart locked (see lock_cart).
        with transaction.atomic():
            locked_cart = lock_cart(user_cart)
            if locked_cart is None:
                # An order used up the user's cart meanwhile: the visitor's cart takes its place.
                session_cart.user = request.user
                session_cart.save()
            else:
                for session_cart_item in session_cart.get_items():
                    properties_dict = {}
                    for pv in session_cart_item.properties.all():
                        key = "{0}_{1}".format(pv.property_group_id, pv.property_id)
                        properties_dict[key] = {
                            "value": pv.value,
                            "property_group_id": pv.property_group_id,
                            "property_id": pv.property_id,
                        }

                    locked_cart.add(
                        session_cart_item.product, properties_dict=properties_dict, amount=session_cart_item.amount
                    )
                session_cart.delete()

    # Clean up the anonymous session key from session
    if "anonymous_session_key" in request.session:
        del request.session["anonymous_session_key"]

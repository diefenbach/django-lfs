# python imports
import json
from decimal import Decimal

# django imports
from django.contrib import messages as django_messages
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.urls import reverse
from django.http import Http404
from django.http import HttpRequest
from django.http import HttpResponse
from django.http import HttpResponseRedirect
from django.http import JsonResponse
from django.shortcuts import render
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.utils.formats import localize, number_format
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

# lfs imports
import lfs.cart.utils
import lfs.voucher.utils
import lfs.discounts.utils
from lfs.caching.utils import lfs_get_object_or_404
from lfs.core.money import sum_money
from lfs.core.signals import cart_changed
from lfs.catalog.models import Product
from lfs.catalog.models import Property
from lfs.cart import utils as cart_utils
from lfs.cart.models import CartItem
from lfs.core.models import Country
from lfs.core.templatetags.lfs_tags import quantity
from lfs.core.utils import LazyEncoder
from lfs.shipping import utils as shipping_utils
from lfs.payment import utils as payment_utils
from lfs.customer import utils as customer_utils
from lfs.settings import lfs_setting


def cart(request, template_name="lfs/cart/cart.html"):
    """
    The main view of the cart.
    """
    added_to_cart_tracking = request.session.pop("added_to_cart_tracking", None)
    if added_to_cart_tracking is not None:
        request.session.pop("cart_items", None)

    return render(
        request,
        template_name,
        {
            "voucher_number": lfs.voucher.utils.get_current_voucher_number(request),
            "cart_inline": cart_inline(request),
            "added_to_cart_tracking": added_to_cart_tracking,
        },
    )


def cart_inline(request: HttpRequest, template_name: str = "lfs/cart/cart_inline.html") -> str:
    """
    The actual content of the cart.

    This is factored out to be reused within 'normal' and ajax requests.
    """
    cart = cart_utils.get_cart(request)
    shopping_url = lfs.cart.utils.get_go_on_shopping_url(request)
    if cart is None:
        return render_to_string(
            template_name,
            request=request,
            context={
                "shopping_url": shopping_url,
            },
        )

    # The goods only: the customer chooses shipping and payment in the checkout, which adds their costs.
    prices = [cart.get_price_gross(request)]
    taxes = [cart.get_tax(request)]

    # get voucher data (if voucher exists)
    voucher_data = lfs.voucher.utils.get_voucher_data(request, cart)

    # get discounts data
    discounts_data = lfs.discounts.utils.get_discounts_data(request)

    discounts, use_voucher = lfs.discounts.utils.choose_discounts(voucher_data, discounts_data)

    for discount in discounts:
        prices.append(-discount["price_gross"])
        taxes.append(-discount["tax"])

    if use_voucher:
        prices.append(-voucher_data["voucher_value"])
        taxes.append(-voucher_data["voucher_tax"])

    # The sums of the rounded parts, as the order will store them (see Cart.get_order_data).
    cart_price = max(sum_money(prices), Decimal("0.00"))
    cart_tax = max(sum_money(taxes), Decimal("0.00"))

    # Calc delivery time for cart (which is the maximum of all cart items)
    max_delivery_time = cart.get_delivery_time(request)

    cart_items = []
    for cart_item in cart.get_items():
        product = cart_item.product
        quantity = product.get_clean_quantity(cart_item.amount)
        cart_items.append(
            {
                "obj": cart_item,
                "quantity": quantity,
                "product": product,
                "product_price_net": cart_item.get_price_net(request),
                "product_price_gross": cart_item.get_price_gross(request),
                "product_tax": cart_item.get_tax(request),
            }
        )

    return render_to_string(
        template_name,
        request=request,
        context={
            "cart": cart,
            "cart_items": cart_items,
            "cart_items_count": int(cart.get_amount_of_items()),
            "cart_price": cart_price,
            "cart_tax": cart_tax,
            "max_delivery_time": max_delivery_time,
            "shopping_url": shopping_url,
            "discounts": discounts,
            "display_voucher": use_voucher,
            "voucher_number": voucher_data["voucher_number"],
            "voucher_value": voucher_data["voucher_value"],
            "voucher_tax": voucher_data["voucher_tax"],
            "voucher_message": voucher_data["voucher_message"],
        },
    )


def _added_cart_items(request: HttpRequest) -> list[CartItem]:
    """Return the items that were just added, in the order they were added; ``session["cart_items"]`` holds their ids.

    Only items of the current cart count, so an item removed since then is left out.
    """
    ids = request.session.get("cart_items", [])
    cart = cart_utils.get_cart(request)
    if not ids or cart is None:
        return []
    items = CartItem.objects.filter(cart=cart, pk__in=ids).select_related("product").in_bulk()
    return [items[pk] for pk in ids if pk in items]


def added_to_cart(request: HttpRequest, template_name: str = "lfs/cart/added_to_cart.html") -> HttpResponse:
    """
    Displays the product that has been added to the cart along with the
    selected accessories.
    """
    cart_items = _added_cart_items(request)
    try:
        accessories = cart_items[0].product.get_accessories()
    except IndexError:
        accessories = []

    cart_items_count = len(cart_items)
    return render(
        request,
        template_name,
        {
            "plural": cart_items_count > 1,
            "cart_items_count": cart_items_count,
            "shopping_url": request.META.get("HTTP_REFERER", "/"),
            "product_accessories": accessories,
            "product": cart_items[0].product if cart_items else None,
            "cart_items": added_to_cart_items(request),
        },
    )


def added_to_cart_items(
    request: HttpRequest, template_name: str = "lfs/cart/added_to_cart_items.html", message: str = ""
) -> str:
    """
    Displays the added items for the added-to-cart view, with ``message`` (e.g. that an accessory was cut to its
    stock) above them.
    """
    total = Decimal("0.00")
    cart_items = []
    for cart_item in _added_cart_items(request):
        total += cart_item.get_price_gross(request)
        product = cart_item.product
        quantity = product.get_clean_quantity(cart_item.amount)

        cart_items.append(
            {
                "product": product,
                "obj": cart_item,
                "quantity": quantity,
                "product_price_net": cart_item.get_price_net(request),
                "product_price_gross": cart_item.get_price_gross(request),
                "product_tax": cart_item.get_tax(request),
            }
        )

    return render_to_string(
        template_name,
        request=request,
        context={
            "total": total,
            "cart_items": cart_items,
            "message": message,
        },
    )


def _limit_to_stock(cart_item: CartItem) -> str:
    """Lower the item's amount to its product's stock if the shop manages the stock and the product cannot be
    ordered beyond it; saves the item then.

    Returns the message telling the customer so, or "" if the amount was within the stock.
    """
    product = cart_item.product
    if not (product.manage_stock_amount and cart_item.amount > product.stock_amount and not product.order_time):
        return ""

    if product.stock_amount == 0:
        message = _("Sorry, but '%(product)s' is not available anymore.") % {"product": product.name}
    elif product.stock_amount == 1:
        message = _("Sorry, but '%(product)s' is only one time available.") % {"product": product.name}
    else:
        message = _("Sorry, but '%(product)s' is only %(amount)s times available.") % {
            "product": product.name,
            "amount": quantity(product.stock_amount),
        }
    cart_item.amount = product.stock_amount
    cart_item.save()
    return message


# Actions
@require_POST
@transaction.atomic
def add_accessory_to_cart(request: HttpRequest, product_id: int) -> HttpResponse:
    """
    Adds the product with passed product_id as an accessory to the cart and
    updates the added-to-cart view. Creates the cart if there is none (e.g. the
    session expired since the page was loaded).

    A configurable product is not added: the customer is sent to its page to
    configure it (with ``HX-Redirect`` for htmx). Raises Http404 for a product
    that is not for sale. Limits the amount to the stock like add_to_cart; the message saying so stands above the
    returned items.

    Only POST (with CSRF token) is accepted, any other method gets 405: a GET could be sent by an <img> on a foreign
    page and put any product into the visitor's cart. Locks the cart (see ``lfs.cart.utils.lock_cart``).
    """
    product = lfs_get_object_or_404(Product, pk=product_id)
    # for product with variants add default variant
    if product.is_product_with_variants():
        variant = product.get_default_variant()
        if variant:
            product = variant
        else:
            return HttpResponse(added_to_cart_items(request))

    # Like any product, an accessory must be for sale.
    if not (product.is_active() and product.is_deliverable()):
        raise Http404()

    # A configurable product needs the customer's choices, which its own page asks for.
    if product.is_configurable_product():
        url = product.get_absolute_url()
        if request.headers.get("HX-Request"):
            return HttpResponse(headers={"HX-Redirect": url})
        return HttpResponseRedirect(url)

    quantity = product.get_clean_quantity_value(request.POST.get("quantity", 1))

    session_cart_items = request.session.get("cart_items", [])
    cart = cart_utils.lock_cart(cart_utils.get_or_create_cart(request)) or cart_utils.create_cart(request)
    cart_item = cart.add(product=product, amount=quantity)
    message = _limit_to_stock(cart_item)

    if cart_item.pk not in session_cart_items:
        request.session["cart_items"] = session_cart_items + [cart_item.pk]

    cart_changed.send(cart, request=request)
    return HttpResponse(added_to_cart_items(request, message=message))


def _number_property_value(prop: Property, raw: str) -> tuple[float | None, str | None]:
    """Return the number a customer entered for ``prop`` and None, or None and the error to show."""
    if not raw.strip():
        return None, _("%(name)s must be given.") % {"name": prop.title}
    try:
        value = lfs.core.utils.atof(raw)
    except ValueError:
        return None, _("%(name)s must be a number.") % {"name": prop.title}

    if (value < prop.unit_min) or (value > prop.unit_max):
        return None, _("%(name)s must be between %(min)s and %(max)s %(unit)s.") % {
            "name": prop.title,
            "min": localize(prop.unit_min),
            "max": localize(prop.unit_max),
            "unit": prop.unit,
        }

    # calculate valid steps
    steps = []
    x = prop.unit_min
    while x < prop.unit_max:
        steps.append("%.2f" % x)
        x += prop.unit_step
    steps.append("%.2f" % prop.unit_max)

    if "%.2f" % value not in steps:
        return None, _("Your entered value for %(name)s (%(value)s) is not in valid step width, which is %(step)s.") % {
            "name": prop.title,
            "value": number_format(value, 2),
            "step": localize(prop.unit_step),
        }
    return value, None


def _select_property_error(prop: Property, value: str) -> str | None:
    """Return the error to show when ``value`` is no option of the select property ``prop``, else None.

    A property that is not required may be left at the product page's "---". Only ASCII digits are taken as an
    option's id: ``isdigit()`` alone also accepts digits such as "²", which the database cannot look up.
    """
    if not prop.required and value == "---":
        return None
    if value.isascii() and value.isdigit() and prop.options.filter(pk=value).exists():
        return None
    return _("Please choose a valid %(name)s.") % {"name": prop.title}


@require_POST
@transaction.atomic
def add_to_cart(request: HttpRequest, product_id: int | str | None = None) -> HttpResponse:
    """
    Adds the passed product with passed product_id to the cart after
    some validations have been taken place. The amount is taken from the posted
    form.

    Only POST (with CSRF token) is accepted, any other method gets 405: a GET could be sent by an <img> on a foreign
    page and fill the customer's cart.

    A product with variants puts its default variant into the cart. Raises Http404 for a product that is not for
    sale or a product with variants without an active variant. Only the configurable properties of the product are
    taken; a field for a property of another product or group is ignored. Invalid property values (a number outside min/max/step, a
    value that is no option of a select property) add nothing and return the errors: as JSON with status 422 if the
    client accepts JSON, else as a message on the product page. The amounts of the product and the chosen
    accessories are limited to their stock, with a message. After adding, a client that accepts JSON gets the URL of
    the page to open (LFS_AFTER_ADD_TO_CART) as ``{"url": ...}``, any other a redirect to it. Locks the cart (see
    ``lfs.cart.utils.lock_cart``).
    """
    data = request.POST
    if product_id is None and data.get("action") == "add-sample-to-cart":
        product_id = data.get("sample_id")

    elif product_id is None and data.get("action") == "add-to-cart":
        product_id = data.get("product_id")

    product = lfs_get_object_or_404(Product, pk=product_id)

    # The parent of variants is not for sale itself: like its product page, take its default variant.
    if product.is_product_with_variants():
        product = product.get_default_variant()
        if product is None:
            raise Http404()

    # Only active and deliverable products can be added to the cart.
    if not (product.is_active() and product.is_deliverable()):
        raise Http404()

    quantity = request.POST.get("quantity", "1.0")
    quantity = product.get_clean_quantity_value(quantity)

    # Validate properties (They are added below)
    properties_dict = {}
    errors: dict[str, str] = {}
    if product.is_configurable_product():
        configurable_property_keys = product.get_configurable_property_keys()
        for key, value in request.POST.items():
            if key.startswith("property-"):
                try:
                    property_group_id, property_id = key.split("-")[1:]
                except ValueError:
                    continue

                # Only the properties the product page offers; one of another product or group is ignored.
                if (property_group_id, property_id) not in configurable_property_keys:
                    continue
                prop = Property.objects.get(pk=property_id)

                if prop.is_number_field:
                    value, error = _number_property_value(prop, value)
                    if error:
                        errors[key] = error
                        continue
                elif prop.is_select_field:
                    error = _select_property_error(prop, value)
                    if error:
                        errors[key] = error
                        continue

                key = "{0}_{1}".format(property_group_id, property_id)
                properties_dict[key] = {
                    "value": value,
                    "property_group_id": property_group_id,
                    "property_id": property_id,
                }

    if errors:
        if "application/json" in request.headers.get("Accept", ""):
            return JsonResponse({"errors": errors}, status=422)
        django_messages.error(request, " ".join(errors.values()))
        return HttpResponseRedirect(product.get_absolute_url())

    if product.get_active_packing_unit():
        quantity = product.get_amount_by_packages(quantity)

    # Locked like every change of the cart, see lock_cart; a cart an order used up meanwhile is replaced.
    cart = cart_utils.lock_cart(cart_utils.get_or_create_cart(request)) or cart_utils.create_cart(request)

    cart_item = cart.add(product, properties_dict, quantity)
    cart_items = [cart_item]

    messages = [_limit_to_stock(cart_item)]

    # Add selected accessories to cart
    for key, value in request.POST.items():
        if key.startswith("accessory"):
            accessory_id = key.split("-")[1]
            try:
                accessory = Product.objects.get(pk=accessory_id)
            except ObjectDoesNotExist:
                continue

            # for product with variants add default variant
            if accessory.is_product_with_variants():
                accessory_variant = accessory.get_default_variant()
                if accessory_variant:
                    accessory = accessory_variant
                else:
                    continue

            # Like the product itself, an accessory must be for sale.
            if not (accessory.is_active() and accessory.is_deliverable()):
                continue

            # Get quantity
            quantity = request.POST.get("quantity-%s" % accessory_id, 0)
            quantity = accessory.get_clean_quantity_value(quantity)

            cart_item = cart.add(product=accessory, amount=quantity)
            messages.append(_limit_to_stock(cart_item))
            cart_items.append(cart_item)

    # Store cart items for retrieval within added_to_cart.
    request.session["cart_items"] = [cart_item.pk for cart_item in cart_items]

    # Store cart items for tracking
    request.session["added_to_cart_tracking"] = cart_utils.cart_items_to_tracking_snapshot(request, cart_items)

    cart_changed.send(cart, request=request)

    # Update the customer's shipping method (if appropriate)
    customer = customer_utils.get_or_create_customer(request)
    shipping_utils.update_to_valid_shipping_method(request, customer, save=True)

    # Update the customer's payment method (if appropriate)
    payment_utils.update_to_valid_payment_method(request, customer, save=True)

    # Save the cart to update modification date
    cart.save()

    url = reverse(lfs_setting("LFS_AFTER_ADD_TO_CART"))

    message = " ".join(m for m in messages if m)
    if message:
        django_messages.warning(request, message)
    if "application/json" in request.headers.get("Accept", ""):
        # The product page's script opens the page itself: following a redirect, fetch would load it and use up the
        # message and the tracking the page shows once.
        return JsonResponse({"url": url})
    return HttpResponseRedirect(url)


@require_POST
@transaction.atomic
def delete_cart_item(request: HttpRequest, cart_item_id: str) -> HttpResponse:
    """Delete the cart item with the given id from the current cart and return the cart's HTML.

    Only POST (with CSRF token) is accepted, any other method gets 405, so an <img> on a foreign page cannot empty
    the cart. Raises Http404 if there is no cart or the item belongs to another cart. Locks the cart (see
    ``lfs.cart.utils.lock_cart``).
    """
    cart = cart_utils.get_cart(request)
    cart = cart and cart_utils.lock_cart(cart)
    if not cart:
        raise Http404

    item = lfs_get_object_or_404(CartItem, pk=cart_item_id)
    if item.cart.id != cart.id:
        raise Http404
    item.delete()

    cart_changed.send(cart, request=request)

    return HttpResponse(cart_inline(request))


@require_POST
@transaction.atomic
def refresh_cart(request: HttpRequest) -> HttpResponse:
    """
    Refreshes the cart after some changes has been taken place, e.g.: the
    amount of a product or shipping/payment method.

    Only POST (with CSRF token) is accepted, any other method gets 405: an amount missing from the request counts as
    0, so a GET from an <img> on a foreign page would delete every item.

    A posted shipping or payment method is taken only if it is valid for the customer; an inactive, invalid, unknown
    or malformed id is ignored. Saves the customer and the cart items. Raises Http404 if there is no cart or
    ``country`` names no country; then nothing is changed. Locks the cart (see ``lfs.cart.utils.lock_cart``).
    """
    cart = cart_utils.get_cart(request)
    cart = cart and cart_utils.lock_cart(cart)
    if not cart:
        raise Http404
    customer = customer_utils.get_or_create_customer(request)

    # Update country
    country_iso = request.POST.get("country")
    if country_iso:
        selected_country = get_object_or_404(Country, code=country_iso.lower())
        customer.selected_country_id = selected_country.id
        if customer.selected_shipping_address:
            customer.selected_shipping_address.country = selected_country
            customer.selected_shipping_address.save()
            customer.selected_shipping_address.save()
        if customer.selected_invoice_address:
            customer.selected_invoice_address.country = selected_country
            customer.selected_invoice_address.save()
            customer.selected_invoice_address.save()
        # NOTE: The customer has to be saved already here in order to calculate
        # a possible new valid shippig method below, which coulb be triggered by
        # the changing of the shipping country.
        customer.save()

    # Update Amounts
    message = ""
    for item in cart.get_items():
        amount = request.POST.get("amount-cart-item_%s" % item.id, "0.0")
        amount = item.product.get_clean_quantity_value(amount, allow_zero=True)

        if item.product.manage_stock_amount and amount > item.product.stock_amount and not item.product.order_time:
            amount = item.product.stock_amount
            if amount < 0:
                amount = 0

            if amount == 0:
                message = _("Sorry, but '%(product)s' is not available anymore.") % {"product": item.product.name}
            elif amount == 1:
                message = _("Sorry, but '%(product)s' is only one time available.") % {"product": item.product.name}
            else:
                message = _("Sorry, but '%(product)s' is only %(amount)s times available.") % {
                    "product": item.product.name,
                    "amount": quantity(amount),
                }

        if item.product.get_active_packing_unit():
            item.amount = item.product.get_amount_by_packages(amount)
        else:
            item.amount = amount

        if amount == 0:
            item.delete()
        else:
            item.save()

    # IMPORTANT: We have to send the signal already here, because the valid
    # shipping methods might be dependent on the price.
    cart_changed.send(cart, request=request)

    # Update shipping method; the default theme's cart no longer sends it, themes overriding the cart may. Only a
    # method valid for the customer is taken; a kept one that is no longer valid becomes the default.
    shipping_method = shipping_utils.get_valid_shipping_method_by_id(request, request.POST.get("shipping_method"))
    if shipping_method:
        customer.selected_shipping_method = shipping_method
    shipping_utils.update_to_valid_shipping_method(request, customer)

    # Update payment method; like the shipping method only sent by themes overriding the cart.
    payment_method = payment_utils.get_valid_payment_method_by_id(request, request.POST.get("payment_method"))
    if payment_method:
        customer.selected_payment_method = payment_method
    payment_utils.update_to_valid_payment_method(request, customer)

    # Last but not least we save the customer ...
    customer.save()

    result = json.dumps(
        {
            "html": cart_inline(request),
            "message": message,
        },
        cls=LazyEncoder,
    )

    return HttpResponse(result, content_type="application/json")


def check_voucher(request):
    """
    Updates the cart after the voucher number has been changed.
    """
    voucher_number = lfs.voucher.utils.get_current_voucher_number(request)
    lfs.voucher.utils.set_current_voucher_number(request, voucher_number)

    result = json.dumps({"html": (("#cart-inline", cart_inline(request)),)})

    return HttpResponse(result, content_type="application/json")

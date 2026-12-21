.. index:: Money, Rounding

.. _money:

==================
Money and rounding
==================

LFS rounds amounts of money in one module, ``lfs.core.money``. Code that calculates prices, for example a payment
add-on or a price calculator, follows its rounding rule and uses its helpers.

The rounding rule
=================

Every amount the customer sees as an amount of its own is rounded to whole cents when it is calculated. It is
rounded half up (away from zero). Totals are the sums of the rounded parts. So a total always matches the parts shown
above it, and an order stores exactly what the cart and the checkout showed.

* **Unit price:** the gross price of one unit with "Price includes tax", the net price with "Price excludes tax".
* **Line of the cart:** the rounded unit price times the quantity, rounded.

  * With "Price includes tax", that is the gross price. The tax is ``round(gross × rate / (100 + rate))`` and the
    net price ``gross − tax``.
  * With "Price excludes tax", it is the net price. The tax is ``round(net × rate / 100)`` and the gross price
    ``net + tax``.

* **Shipping, payment, discounts, voucher:** each is rounded. The net price is ``gross − tax``.
* **Total and tax of the cart and the order:** the sums of the rounded lines, shipping, payment, discounts and
  voucher, never below zero.

Tax is calculated per line, not per tax rate on the total. Quantities count with six decimal places.

These parts of LFS apply this rule:

* the cart (``CartItem.get_unit_amounts``, ``CartItem.get_line_amounts``, the totals of ``Cart``),
* the costs of shipping and payment (``lfs.shipping.utils.get_shipping_costs``,
  ``lfs.payment.utils.get_payment_costs``),
* ``Discount`` and ``Voucher``,
* the price calculators (``lfs.plugins.PriceCalculator``, ``lfs.plugins.ShippingMethodPriceCalculator``) and the
  price methods of ``Product``. So the product page shows the unit price the cart charges.

Money is ``Decimal``
====================

Every amount LFS calculates is a ``Decimal`` rounded to cents. This applies to the prices of products and price
calculators, the lines and totals of the cart, the costs of shipping and payment, discounts and the voucher. It also
applies to the dictionaries of ``Cart.get_order_data``, ``get_voucher_data`` and ``get_discounts_data``. Tax rates are
``Decimal`` percentages.

Calculate with them as ``Decimal``. ``Decimal`` and ``float`` cannot be added or multiplied (``TypeError``). A
``Decimal`` is only equal to a float that has exactly its value (``Decimal("0.30") != 0.3``). Turn an own number into
a ``Decimal`` with ``to_decimal`` (a rate, a factor) or ``round_money`` (an amount).

The database fields are ``Decimal`` too (``DecimalField``):

* **Amounts** have two decimal places (``max_digits=12``). These are the prices of products (``price``,
  ``for_sale_price``, ``effective_price``), of properties and their options, and of shipping and payment methods and
  their prices. They also include the value of a price criterion, ``effective_from`` and ``value`` of vouchers, the
  value of discounts, and every amount of orders and order items.
* **Tax rates** have two decimal places (``max_digits=5``): ``Tax.rate`` and ``CustomerTax.rate``.
* **Quantities** have six decimal places (``max_digits=15``). These are the amount of cart items and order items,
  the packing unit, base price amount and stock amount of products, and the quantity of accessories.

Measures that are no money and are not multiplied with money stay floats. These are weight, height, length and width
of products and their criteria, the limits and steps of properties, and the steps of filters and delivery times.

A quantity that a customer or a form sends is read with ``Product.get_clean_quantity_value(quantity)``. It returns a
``Decimal`` with six decimal places (``Decimal("2.500000")``). For products with an integer quantity field it
returns a whole number. For anything that is no finite number or too large for a quantity it returns 1.

A field holds the assigned value until the object is read again. Assign ``Decimal`` amounts, not floats. Otherwise
the next calculation with the unsaved object fails. Aggregates such as ``Sum("price")`` return ``Decimal``.

The structured data of the product page (JSON-LD for search engines) shows the gross price the customer pays. While a
product is on sale, it shows the sale price. This also applies to products whose prices are net, because Google
Merchant compares the price with the price in the checkout. Themes take it from the template tag
``{% offer_price product %}`` of ``lfs_seo_tags``.

Where a number is needed, convert on purpose. Analytics snapshots
(``lfs.cart.utils.cart_items_to_tracking_snapshot``, ``lfs.order.utils.order_to_tracking_snapshot``) give
``float(round_money(amount))``, because analytics expect numbers. ``DjangoJSONEncoder`` writes a ``Decimal`` as a
string. LFS's own JSON answers contain only rendered HTML and formatted prices.

The helpers
===========

.. code-block:: python

    from decimal import Decimal
    from lfs.core.money import MoneyAmounts, round_money, sum_money, to_quantity

    round_money(0.05 * 10 * 1.19)                  # Decimal("0.60"), although the float is 0.5949999999999999
    to_quantity(3 * 1.3)                           # Decimal("3.900000")
    sum_money([0.1, 0.2, -0.3])                    # Decimal("0.00")
    MoneyAmounts.from_net(0.5, Decimal("19"))      # gross 0.60, net 0.50, tax 0.10
    MoneyAmounts.from_gross(45.99, Decimal("19"))  # gross 45.99, net 38.65, tax 7.34

``round_money(value)``
    Rounds an amount half up to cents and returns a ``Decimal``. A float is first freed of its noise below a
    billionth. So a value that should be exactly half a cent is rounded up. This is the one place where LFS rounds
    money. Do not call ``quantize`` on amounts elsewhere.

``sum_money(amounts)``
    The sum of the amounts, each rounded to cents.

``to_quantity(value)``
    Rounds a quantity half up to six decimal places.

``to_decimal(value)``
    A float as ``Decimal`` without its noise, unrounded. Use it for tax rates and other numbers that are multiplied
    with money.

``MoneyAmounts``
    The rounded ``gross``, ``net`` and ``tax`` of a price, where gross is always net plus tax.
    ``from_gross(gross, rate)`` and ``from_net(net, rate)`` apply the rule for lines. ``from_gross_and_tax(gross,
    tax)`` rounds both and takes the difference as the net price. It is meant for amounts whose tax is no share of
    one rate.

``calculated_money(value, calculator, method)``
    The result of a price calculator's ``method`` as a ``Decimal``. LFS calls it wherever it calls a calculator. A
    ``Decimal`` is returned as it is. A float or int (from a calculator written for LFS 1.x) is rounded to cents, with
    a ``DeprecationWarning`` that names the calculator.

The template filters ``currency`` and ``decimal_l10n`` round a ``Decimal`` half up. A float, for example from an own
calculation, first loses its noise as in ``round_money`` (``0.05 * 10 * 1.19`` is shown as 0.60). The filter
``quantity`` shows a ``Decimal`` quantity without trailing zeros (``2.500000`` as 2.5).

The amounts of a cart item are calculated once per request
==========================================================

``CartItem.get_unit_amounts`` and ``get_line_amounts`` are calculated once per request for each stored state of the
item (its amount and modification date). So are every price of a cart item and the totals of the cart. They are kept
on the request (``request._lfs_cart_item_amounts``). The cart, its totals, the checkout and the order ask for them
many times. Each calculation asks the price calculator, the tax rate and the selected options.

The cache only notices a change of the item itself. Code may change something else the amounts depend on within a
request: the customer's country or tax, the price or tax of a product, or the price of an option. If it then asks the
same cart item again, it gets the amounts calculated first. The customer's tax rate is kept per request the same way.
Delete ``request._lfs_cart_item_amounts`` after such a change, or calculate in the next request.

Code that sends an amount to a payment provider sends the amount of the order or the cart as it is (for example
``round_money(order.price)``). It does not recalculate it from the lines.

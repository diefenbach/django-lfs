.. index:: Money, Rounding

.. _money:

==================
Money and rounding
==================

LFS rounds amounts of money in one module, ``lfs.core.money``. This page describes the rounding rule and the helpers
for code that calculates prices, for example a payment add-on or a price calculator.

The rounding rule
=================

Every amount the customer sees as an amount of its own is rounded to whole cents, half up (away from zero), when it
is calculated. Totals are the sums of the rounded parts. So a total always matches the parts shown above it, and an
order stores exactly what the cart and the checkout showed.

* **Unit price:** the gross price of one unit with ``Price includes tax``, the net price with ``Price excludes tax``.
* **Line of the cart:** the rounded unit price times the quantity, rounded. With ``Price includes tax`` that is the
  gross price; the tax is ``round(gross × rate / (100 + rate))`` and the net price ``gross − tax``. With ``Price
  excludes tax`` it is the net price; the tax is ``round(net × rate / 100)`` and the gross price ``net + tax``.
* **Shipping, payment, discounts, voucher:** each rounded; the net price is ``gross − tax``.
* **Total and tax of the cart and the order:** the sums of the rounded lines, shipping, payment, discounts and
  voucher, never below zero.

Tax is calculated per line, not per tax rate on the total. Quantities count with three decimal places.

The cart (``CartItem.get_unit_amounts``, ``CartItem.get_line_amounts``, the totals of ``Cart``), the costs of shipping
and payment (``lfs.shipping.utils.get_shipping_costs``, ``lfs.payment.utils.get_payment_costs``), ``Discount`` and
``Voucher`` apply this rule. Prices are still stored as floats; the methods return floats of the rounded amounts.
Price calculators return unrounded prices as before.

The helpers
===========

.. code-block:: python

    from decimal import Decimal
    from lfs.core.money import MoneyAmounts, round_money, sum_money, to_quantity

    round_money(0.05 * 10 * 1.19)                  # Decimal("0.60"), although the float is 0.5949999999999999
    to_quantity(3 * 1.3)                           # Decimal("3.900")
    sum_money([0.1, 0.2, -0.3])                    # Decimal("0.00")
    MoneyAmounts.from_net(0.5, Decimal("19"))      # gross 0.60, net 0.50, tax 0.10
    MoneyAmounts.from_gross(45.99, Decimal("19"))  # gross 45.99, net 38.65, tax 7.34

``round_money(value)``
    Rounds an amount half up to cents and returns a ``Decimal``. A float is first freed of its noise below a
    billionth, so a value that should be exactly half a cent is rounded up. The one place where LFS rounds money:
    don't call ``quantize`` on amounts elsewhere.

``sum_money(amounts)``
    The sum of the amounts, each rounded to cents.

``to_quantity(value)``
    Rounds a quantity half up to three decimal places.

``to_decimal(value)``
    A float as ``Decimal`` without its noise, unrounded; for tax rates and other numbers that are multiplied with
    money.

``MoneyAmounts``
    The rounded ``gross``, ``net`` and ``tax`` of a price, where gross is always net plus tax. ``from_gross(gross,
    rate)`` and ``from_net(net, rate)`` apply the rule for lines; ``from_gross_and_tax(gross, tax)`` rounds both and
    takes the difference as the net price, for amounts whose tax is no share of one rate.

Code that sends an amount to a payment provider should send the amount of the order or the cart as it is (for
example ``round_money(order.price)``), not recalculate it from the lines.

.. index:: Price Calculator

==========================================
How to add a custom product pricing module
==========================================

A price calculator decides how LFS calculates the price of a product from the price entered in the management
interface. LFS ships with two calculators:

* "Price includes tax" (``lfs.gross_price.calculator.GrossPriceCalculator``)
* "Price excludes tax" (``lfs.net_price.calculator.NetPriceCalculator``)

Both inherit from ``lfs.plugins.PriceCalculator``.

The example below is a price calculator under which logged-in customers pay 10 percent less.

Write the calculator
====================

Put the class into an app of the project, e.g. ``myshop/pricing.py``. The simplest way is to inherit from one of
LFS's calculators and change only what differs. Here the entered price includes tax. So the class inherits from the
gross price calculator. It changes ``get_price``, the price before taxes are calculated:

.. code-block:: python

    from decimal import Decimal

    from lfs.core.money import round_money
    from lfs.gross_price.calculator import GrossPriceCalculator


    class MemberPriceCalculator(GrossPriceCalculator):
        """Gross prices, with 10 % off for logged-in customers."""

        def get_price(self, with_properties=True, amount=1):
            price = super().get_price(with_properties, amount)
            # The request is None when LFS calculates prices outside a request, e.g. when it saves a product.
            user = getattr(self.request, "user", None)
            if user is not None and user.is_authenticated:
                price = round_money(price * Decimal("0.9"))
            return price

Prices are ``Decimal`` amounts rounded to cents (see :doc:`/developer/money`). Calculate with ``Decimal``, not with
floats, and round a price you calculate with ``round_money``. The net and gross prices, the sale prices and the base
prices follow from ``get_price`` by LFS's rounding rule.

Within the calculator, ``self.product`` is the product. ``self.request`` is the current request (or ``None``).

A calculator that inherits from ``lfs.plugins.PriceCalculator`` directly must implement these methods (see the two
calculators of LFS):

* ``get_price_net`` and ``get_price_gross``,
* the standard and for-sale variants of both,
* ``price_includes_tax``.

Plug it in
==========

#. Add the app to ``INSTALLED_APPS``. This is only needed if it has models or templates.

#. Offer the calculator in the settings, together with the LFS calculators to keep:

   .. code-block:: python

       LFS_PRICE_CALCULATORS = [
           ["lfs.gross_price.calculator.GrossPriceCalculator", _("Price includes tax")],
           ["lfs.net_price.calculator.NetPriceCalculator", _("Price excludes tax")],
           ["myshop.pricing.MemberPriceCalculator", _("Member prices")],
       ]

#. Select it for a product ("Data" tab, "Price calculator"). Or select it as the default of the shop ("Shop / Shop
   settings", "Default Values", "Price calculator"). Products without their own calculator use the default.

A product of 34.90 now costs 34.90 for visitors and 31.41 for logged-in customers.

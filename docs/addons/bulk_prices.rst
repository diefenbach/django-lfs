.. index:: Bulk prices

=============================
Bulk prices (lfs-bulk-prices)
=============================

Bulk prices make a product cheaper per piece the more a customer buys, e.g. "8.50 each from 10 pieces". The product
page shows the tiers. It updates the price when the customer changes the quantity.

Installation
============

.. code-block:: python

    INSTALLED_APPS = [..., "lfs_bulk_prices"]

    LFS_PRICE_CALCULATORS = [
        ["lfs.gross_price.calculator.GrossPriceCalculator", _("Price includes tax")],
        ["lfs.net_price.calculator.NetPriceCalculator", _("Price excludes tax")],
        ["lfs_bulk_prices.calculator.BulkPricesCalculator", _("Bulk prices")],
    ]

    # urls.py
    path("bulk-prices/", include("lfs_bulk_prices.urls")),

Then run ``python manage.py migrate``.

Usage
=====

#. On the "Data" tab of a product, select "Bulk prices" in the field "Price calculator" and save. The product gets the tab
   "Bulk prices".

#. On that tab, click "Add Price Tier" for every tier. Enter its "Minimum Quantity" and "Price per Unit", then save.

   * The first tier is the "Base Price".
   * "Percentual" shows a tier's price as a percentage of the base price. Entering a percentage
     calculates the price from it.

.. image:: /images/addon_bulk_prices.png
   :alt: The Bulk prices tab of a product with three price tiers

.. warning::

    Give the base price the minimum quantity 1. The calculator takes the tier with the highest minimum quantity that
    the ordered quantity reaches. Below the first tier, the price is 0.

For a product with variants, the tiers of the product apply to every variant without tiers of its own.

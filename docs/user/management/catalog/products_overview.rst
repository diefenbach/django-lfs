.. index:: Product, Price Calculator

.. _products_overview_management_interface:

=================
Products Overview
=================

This section describes the products overview (``Catalog / Product overview``): a table of all products, the newest
first, with ``Image``, ``Name``, ``SKU``, ``Type``, ``Categories``, ``Price``, ``Stock`` and ``Status``. Variants are
not listed; you find them on the :ref:`Variants tab <products_management_variants>` of their product.

.. image:: /images/manage_products_overview.png
   :alt: The products overview with the filter on the left

Filter
======

The filter on the left shows only the products that match all its fields:

Name (``Filter by name...``)
    Products whose name or short description contains the entered text.

SKU
    Products whose SKU contains the entered text.

Product type
    ``Standard``, ``Product with variants`` or ``Configurable product``.

Price calculator
    Products with the selected price calculator; for the shop's default price calculator also the products that
    select none.

Status
    ``Active`` or ``Inactive`` products.

Stock
    ``Out of stock``: products that manage their stock amount and have a stock amount of zero or less, and products
    with a variant that does.

    ``Low stock``: the products of the tile ``Low stock`` of the :ref:`dashboard <dashboard_management>`: active
    products that manage their stock amount and have a stock amount from 1 up to the threshold you set at the tile (5
    until you change it), and products with a variant that does.

Click ``Search`` to filter and ``Reset`` to show all products again. A select set to ``All`` does not filter.

Actions
=======

Click a row or the eye (``Edit Product``) to open the product in the :ref:`product management
<products_management>`; you delete a product there. The arrow out of a box (``View in shop``) opens the product in the
shop, in a new tab. Click a column heading to sort by it (see :doc:`/user/management/lists`).

The number above the table counts all products the filter finds. The table shows 50 products at first and loads more
while you scroll down.

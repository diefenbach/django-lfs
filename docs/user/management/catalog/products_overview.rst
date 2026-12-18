.. index:: Product, Price Calculator

.. _products_overview_management_interface:

=================
Products Overview
=================

The product overview shows all products of the shop in one table, to find and compare them quickly. It is under
"Catalog" > "Product overview". The newest products come first. The table has these columns:

* "Image"
* "Name"
* "SKU"
* "Product type"
* "Categories"
* "Price"
* "Stock"
* "Status"

Variants are not listed. They are on the :ref:`Variants tab <products_management_variants>` of their product.

.. image:: /images/manage_products_overview.png
   :alt: The products overview with the filter on the left

Filter
======

The filter on the left shows only the products that match all its fields:

Name
    The field "Filter by name...". Products whose name or short description contains the entered text.

SKU
    Products whose SKU contains the entered text.

Product type
    One of "Standard", "Product with variants" and "Configurable product".

Price calculator
    Products with the selected price calculator. For the shop's default price calculator, this includes the products
    that select none.

Status
    "Active" or "Inactive" products.

Stock
    "Out of stock": active products that manage their stock amount and have a stock amount of zero or less. Products
    with such a variant are included.

    "Low stock": the products of the tile "Low stock" of the :ref:`dashboard <dashboard_management>`. These are
    active products that manage their stock amount and have a stock amount from 1 up to the threshold set at the
    tile (5 until changed). Products with such a variant are included.

    With a stock filter, a product with variants is followed by the variants the filter finds. They are indented,
    each with its options and stock amount. Click one to open the variant. The product's "Stock" column says how many
    of its variants these are (``2 of 3 variants``).

    A line above the table counts the articles (products and variants) the filter finds, as the tiles of the
    dashboard count them. It also counts the products they belong to (``Out of stock: 33 articles in 13
    products``).

    .. image:: /images/manage_products_overview_out_of_stock.png
       :alt: The products overview filtered by Out of stock, with the variants under their product

Click "Apply" to filter and "Reset" to show all products again. A select set to "All" does not filter.

Actions
=======

Click a row or the eye "Edit product" to open the product in the :ref:`product management <products_management>`. A
product is deleted there. The arrow out of a box, "View in shop", opens the product in the shop, in a new tab. Click a column heading to sort by it (see :doc:`/user/management/lists`).

The number above the table counts all products the filter finds. The table shows 50 products at first and loads more
on scrolling down.

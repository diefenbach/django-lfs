.. index:: Variants

==================================
How To Add a Product with Variants
==================================

This how-to adds a linen napkin in three colours: one product with three
variants. The customer selects a colour.

Add the product
===============

#. Go to "Catalog" / "Products" and click "Add product".

#. Select the "Product type" "Product with variants". Enter the "Name" ``Linen napkin`` and the "Slug"
   ``linen-napkin``, and click "Add product".

#. On the "Data" tab, enter the "SKU" (``NP-4040``) and the "Price" (``12.90``) and select the "Tax". Check
   "Active" and click "Save" at the bottom of the screen.

   Enter the price **before** adding the variants. New variants take the price of the product.

Add the colours
===============

#. Go to the "Variants" tab.

#. Under "Local properties", enter ``Colour`` as "New property name" and click "Add property".

#. Below ``Colour``, enter ``Sage, Charcoal, Natural`` (comma separated) and click "Add option".

#. Click "Save" at the bottom of the screen. Nothing on the tab is stored before.

.. note::

    Local properties belong only to this product. The select properties of the property groups assigned on the
    "Properties" tab can be used as well. They also appear under "Add Variants".

Add the variants
================

#. Under "Add Variants", select "All" for ``Colour`` and click "Add variants". The list of variants gets one row
   per colour, marked "New". The rows have the slugs ``linen-napkin-sage`` and so on, the SKUs ``NP-4040-1`` and
   so on, and the price of the product.

#. Check "Active" for all of them. New variants are inactive. The checkbox in the column heading checks the whole
   column.

#. Select the "Default" variant. It is preselected on the product page.

#. Click "Save". Only now are the variants created.

.. image:: /images/howto_variants.png
   :alt: The list of variants of the linen napkin

A variant takes the name, SKU and price of the product. To give it its own value,
check the box beside the field in its row and enter the value, for example a
higher price for one colour.

The pencil opens the page of a variant with all its fields. The arrow opens it
in the shop. Drag a variant by its handle to change the order in which the shop
offers the variants.

How the shop shows the variants
===============================

"Display type" at the bottom of the tab decides how customers choose:

* "List" shows all variants in a list;
* "Select" shows a select box per property.

Select it and click "Save".

"Category variant" decides which variant category pages show, for example the
default variant or the cheapest one. With "Automatic" in the column "Default",
it also decides which variant the product page opens with.

Click "View in shop" to see the napkin in the shop. The customer selects the
colour, and the page shows that variant.

See also
========

* :ref:`The Variants tab <products_management_variants>`
* :doc:`Products Concept </user/concepts/products>`
* :doc:`Properties Concept </user/concepts/properties>`

.. index:: Configurable Product

=================================
How To Add a Configurable Product
=================================

This how-to adds a linen cushion that customers order in three sizes. The bigger
sizes cost more.

Unlike a product with variants, a configurable product is one product. The
customer's choice is stored with the cart item and the order.

Add the property
================

#. Go to "Properties" / "Properties" and click "Add property". Enter the name ``Size``.

#. On the property's page:

   * enter the "Title" ``Size`` (shown to customers);
   * check "Configurable";
   * select the "Type" "Select field";
   * check "Display price" and "Add price".

   Click "Save" at the bottom of the screen.

#. Under "Select field options", add the options with their prices, one after the other. Enter the "Name" and the
   "Price" and click "Add":

   * ``40 × 40 cm`` / ``0``
   * ``50 × 50 cm`` / ``4``
   * ``60 × 60 cm`` / ``8``

   Click "Save".

   With "Add price", the price of the selected option is added to the price of the product. With "Display price",
   the shop shows it beside the option.

Add the property group
======================

#. Go to "Properties" / "Property groups", click "Add property group" and name it ``Cushions``.

#. On the "Properties" tab, drag ``Size`` from the properties on the left into the properties of the group. Click
   "Save".

Add the product
===============

#. Go to "Catalog" / "Products" and click "Add product". Select the "Product type" "Configurable product". Enter
   the "Name" ``Linen cushion`` and the "Slug", and click "Add product". The product type can be changed later on the "Data" tab
   ("Product type").

#. On the "Data" tab, enter the price of the smallest size (``24.90``) and select the "Tax". Check "Active" and
   click "Save" at the bottom of the screen.

#. On the "Properties" tab, type ``Cushions`` into "Add property group" and click the group in the list.

#. Optionally, select the default size under "Default values". It is preselected on the product page.

#. Click "Save" at the bottom of the screen.

That's it
=========

Click "View in shop". The product page has a select box ``Size`` with the
options and their prices (``50 × 50 cm / 4.00 EUR``). In the cart, the cushion
costs its price plus the price of the selected size, for example 32.90 for
``60 × 60 cm``.

Properties of the types "Float field" and "Text field" ask the customer for a
number or a text instead.

See Also
========

* :ref:`Product Concepts <products_concepts_configurable_product>`
* :doc:`Property Concepts </user/concepts/properties>`
* :ref:`Properties management <properties_management>`

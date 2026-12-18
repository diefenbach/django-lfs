.. index:: Filter

==========================
How To Add Product Filters
==========================

This how-to lets customers filter the kitchen textiles by colour. In the end,
the category page shows a filter with the price range and the colours. Each
colour shows the number of its products.

.. image:: /images/howto_filters_shop.png
   :alt: A category page with the filter: price range and colours

Add the filter portlet
======================

The filter is a :term:`portlet`. Assigned to the shop, it appears on all
categories.

#. Go to "Shop" / "Shop settings", tab "Portlets".

#. Drag the portlet type "Filter" from "Add new portlet" into the slot "Left". By default, it shows the product
   filters and the price filters. To change that, click the pencil beside it.

#. Click "Save" at the bottom of the screen.

Add the property
================

#. Go to "Properties" / "Properties", click "Add property" and name it ``Colour``.

#. Enter the "Title" ``Colour`` and check "Filterable". Select the "Type" "Select field" and click "Save" at the
   bottom of the screen.

#. Under "Select field options", add ``Sage``, ``Charcoal`` and ``Natural``: enter the "Name" and click "Add".
   Click "Save".

Add the property group
======================

#. Go to "Properties" / "Property groups", click "Add property group" and name it ``Textiles``.

#. On the "Properties" tab, drag ``Colour`` from the properties on the left into the properties of the group.
   Click "Save".

#. On the "Products" tab, select the textiles on the left and drag them into the products of the group. Click
   "Save".

Give the products their colour
==============================

For every product:

#. Go to its "Properties" tab.

#. Under "Filter values", check its colour. To show the colour on the product page as well, check it under
   "Displayed values" too.

#. Click "Save" at the bottom of the screen.

That's it
=========

The category ``Kitchen textiles`` now shows the filter. A customer who checks
``Sage`` sees only the sage apron. The numbers in brackets count the products per
colour.

See also
========

* :doc:`Properties Concept </user/concepts/properties>`
* :ref:`The Properties tab of a product <products_management_properties>`

.. index:: Property

.. _local_properties_concepts:

================
Local Properties
================

Overview
========

A local property is a choice that only one :ref:`product with variants
<products_concepts_product_with_variants>` has, for example the motifs of one
poster. LFS creates the variants of this product from it. As a :doc:`global
property </user/concepts/properties>`, such a choice would only clutter the
list.

Create a local property on the :ref:`"Variants" tab
<products_management_variants>` of the product:

#. Enter its name under "New property name" and click "Add property".
#. Enter its options, separated by semicolons, and click "Add option".
#. Click "Save".

Then create the variants under "Add Variants" (see :doc:`/user/howtos/how_to_variants`).
Its options can be combined with the other properties of the product.

Compared with global properties
===============================

A local property

* is always a select field;
* belongs to no property group and appears neither under "Catalog" › "Properties" nor on other products;
* can only be used for variants: it cannot be shown on the product page as a displayed value, offered in the
  filter, or chosen by customers on a configurable product;
* has options without prices.

Changing and deleting
=====================

The local properties of a product, their options and their order are managed on
the product's "Variants" tab. They are saved with the other changes of the tab.

When a local property is deleted, its variants stay. They lose the value they
had for this property.

See Also
========

* :doc:`Global Properties </user/concepts/properties>`
* :ref:`Product with Variants <products_concepts_product_with_variants>`
* :ref:`Variants tab of a product <products_management_variants>`
* :doc:`/user/howtos/how_to_variants`

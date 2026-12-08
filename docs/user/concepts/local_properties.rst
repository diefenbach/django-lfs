.. index:: Property

.. _local_properties_concepts:

================
Local Properties
================

This section describes the concept of local properties.

Overview
========

A local property belongs to a single :ref:`product with variants <products_concepts_product_with_variants>` and is
used only to create its variants. It suits a choice that only this product has, e.g. the motifs of one poster, which
would only clutter the list of :doc:`global properties </user/concepts/properties>`.

A local property is created on the :ref:`Variants tab <products_management_variants>` of the product: enter its name
and click ``Add property``, then add its options, separated by commas, with ``Add option``, and click ``Save``. The
variants are then created from its options, alone or combined with other properties of the product.

Compared with global properties
===============================

A local property

* is always a select field;
* belongs to no property group and appears neither under Catalog › Properties nor on other products;
* can only be used for variants: it cannot be shown on the product page as a displayed value, offered in the
  filter, or chosen by customers on a configurable product;
* has options without prices.

Changing and deleting
=====================

The local properties of a product, their options and their order are managed on its Variants tab, and saved with
the other changes of the tab. When a local property is deleted, its variants stay, but lose the value they had for
it.

See Also
========

* :doc:`Global Properties </user/concepts/properties>`
* :ref:`Product with Variants <products_concepts_product_with_variants>`
* :ref:`Variants tab of a product <products_management_variants>`
* :doc:`/user/howtos/how_to_variants`

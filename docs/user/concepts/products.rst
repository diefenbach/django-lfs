.. index:: Product

.. _products_concepts:

========
Products
========

Overview
========

Products are the goods a shop sells. Each product has descriptions, prices,
images, stock data and more. All fields in detail: :doc:`Products in the
management interface </user/management/catalog/products>`.

.. _product_types_label:

LFS has three product types:

* default products
* configurable products
* products with variants

Choose the type in the field "Product type" when adding a product. It can be
changed later on the :ref:`"Data" tab <products_management_data>`.

.. index:: single: Product; Default

.. _products_concepts_product:

Default Product
===============

The default product is the simplest product type. The other types build on it.
Among other things, it has:

* descriptions
* price, base price and unit
* images and attachments
* :ref:`accessories <marketing_concepts_accessories>` and :ref:`related products <marketing_concepts_related_products>`
* stock data
* SEO data
* :ref:`portlets <portlets_concepts>` and :ref:`properties <properties_concepts>`

.. index:: single: Product; Configurable

.. _products_concepts_configurable_product:

Configurable Product
====================

With a configurable product, customers put the product together themselves.
They choose options of properties, for example one of the options ``red``,
``yellow`` or ``green`` of the property ``Color``. Some properties are required,
others optional.

Options can have a price of their own. The total price is the product's price
plus the prices of the chosen options.

.. seealso::

    * :doc:`/user/howtos/how_to_configurable_product`

.. index:: single: Product; with Variants

.. _products_concepts_product_with_variants:

Product with Variants
=====================

With a product with variants, customers choose one of several similar versions,
for example a T-shirt in different colours. It consists of a base product and
its variants.

Base product
------------

The base product itself cannot be bought. It groups the variants and passes its
data on to them. The variants are created from the base product's :doc:`global
<properties>` and :doc:`local properties <local_properties>`. Each variant is
one combination of options, for example ``Color`` ``red`` and ``Size`` ``M``.

.. index:: single: Product; Variant

.. _products_concepts_variant:

Variant
-------

Variants can be bought. Each variant is a product of its own, with its own
price, name and SKU. Without its own values, a variant takes the data of its
base product. Each field can be overridden per variant.

.. seealso::

    * :doc:`/user/howtos/how_to_variants`

See Also
========

* :doc:`Product Management Interface </user/management/catalog/products>`

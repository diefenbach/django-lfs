.. index:: Product

.. _products_concepts:

========
Products
========

This section describes the different product types of LFS.

Overview
========

Products are the most essential content object of LFS. They are the goods the
shop sells to customers. A product manages a lot of data that matters for an
online shop. The :doc:`product management interface reference
</user/management/catalog/products>` describes all data fields in detail.

.. _product_types_label:

LFS has three types of products: default products, configurable products and
products with variants. The type is chosen when the product is added ("Product
type"). It can be changed later on the product's :ref:`"Data" tab
<products_management_data>` ("Product type"). The following sections describe
the types in more detail.

.. index:: single: Product; Default

.. _products_concepts_product:

Default Product
===============

This is the simple, straightforward product of LFS. All other product types are
based on it. It handles a lot of information, for example:

    * General descriptions
    * Prices, base prices and units
    * Images
    * Attachments
    * :ref:`Accessories <marketing_concepts_accessories>`
    * :ref:`Related products <marketing_concepts_related_products>`
    * Stock data
    * SEO Data
    * :ref:`Portlets <portlets_concepts>`
    * :ref:`Properties <properties_concepts>`

The rest of this documentation describes each of them in more detail.

.. index:: single: Product; Configurable

.. _products_concepts_configurable_product:

Configurable Product
====================

A configurable product has several properties with options. The customer can or
must choose from them. An example is a property ``Color`` with the options
``red``, ``yellow`` and ``green``.

The selected options can change the total price of the product. The total price
is the base price plus the prices of the selected options.

.. seealso::

    * :doc:`/user/howtos/how_to_configurable_product`

.. index:: single: Product; with Variants

.. _products_concepts_product_with_variants:

Product with Variants
=====================

With a *product with variants*, the customer chooses from any number of similar
variants. It consists of two parts: the base and the variants.

Base
----

The base cannot be sold to customers. It serves as a container for the variants
and provides default data that the variants can inherit.

The variants of a base are created from :doc:`global <properties>` and
:doc:`local properties <local_properties>`, for example the property ``Color``
with the options ``red``, ``yellow`` and ``green``. Each variant stands for a
unique combination of options of all properties of the base.

.. index:: single: Product; Variant

.. _products_concepts_variant:

Variant
-------

Variants can be sold to customers. Each variant is a separate product with its
own data, for example its own price, name and SKU. By default, a variant
inherits all data from the base. Each field can be overridden per variant.

.. seealso::

    * :doc:`/user/howtos/how_to_variants`

See Also
========

* :doc:`Product Management Interface </user/management/catalog/products>`

.. index:: Property

.. _properties_concepts:

==========
Properties
==========

Overview
========

Properties describe products with data fields of their own, for example
``Color``, ``Size`` or ``Weight``. A property is created once in the
:ref:`Properties management interface <properties_management>`. Any number of
products can use it. Its value is entered per product.

Depending on its setup, a property serves one or more of these purposes:

* to display information on the product page;
* to :ref:`filter <portlets_concepts_filter>` the products of a category;
* to let customers choose or enter a value on a :ref:`configurable product <products_concepts_configurable_product>`;
* to create the variants of a :ref:`product with variants <products_concepts_product_with_variants>`.

Property groups
===============

Products get their properties through property groups. A property group bundles
properties, for example a group ``Clothes`` with the properties ``Color`` and
``Size``.

* A product belongs to any number of groups and has all their properties.
* A property can belong to any number of groups.

The groups are managed in the :ref:`Property Groups management interface
<property_groups_management>`. There, add properties and products to a group
and set the order of its properties. The groups of a single product and the
values of its properties are set on the :ref:`"Properties" tab of the product
<products_management_properties>`.

.. warning::

    A product loses its values of a property in these cases:

    * the product is removed from the group;
    * the property is removed from the group;
    * the property or the group is deleted;
    * an option of the property is deleted (for the values that use it);
    * "Filterable" is unchecked (the filter values).

.. _properties_concepts_types:

Types
=====

Every property has one of three types. Changing the type of a property deletes
all its values on products.

Text field
----------

The value is any text. It has no further meaning for LFS.

Float field
-----------

The value is a number. "Min", "Max" and "Step" limit the numbers a customer can
enter on a configurable product:

* the number must be between "Min" and "Max";
* it must be "Min" plus a multiple of "Step", or "Max".

For example, with "Min" 1, "Max" 3 and "Step" 0.5 a customer can enter 1, 1.5,
2, 2.5 and 3.

"Decimal places" sets how many decimals the customer's number shows in the cart
and the order.

Select field
------------

The value is one of a list of options, for example ``red``, ``green`` and
``blue``. Every option has a name and a price. The options appear in the order
they were added.

The price of an option matters only on a configurable product:

* "Display price" shows it next to the option;
* "Add price" adds the price of the selected option to the price of the product.

Only select fields can be used for variants.

Uses
====

A property can serve several purposes at once. A checkbox of the property
switches on each purpose. The :ref:`"Properties" tab of the product
<products_management_properties>` then asks for the values the purpose needs.

Display on product
    The product page shows the property with its value. The value is entered as
    a "Displayed value". Several values of a select field appear in one line,
    separated by commas.

Filterable
    The :ref:`filter portlet <portlets_concepts_filter>` of a category offers
    the property. The value is entered as a "Filter value". For a select field,
    several options can be selected, so each of them finds the product.

    For text and select fields, the filter lists the values with the number of
    matching products. For a float field, it offers a range ("From" and "To").
    The range is preset with the smallest and largest value in the category.

    The values of filterable properties of variants become filter values
    automatically.

Configurable
    On a configurable product, the customer selects an option (select field) or
    enters a value (text or float field). This happens before the product is
    added to the cart. For a select field, "Required" removes the empty choice,
    so the customer must choose an option. A float field must always be filled
    in, whether required or not. A text field may stay empty. The value entered
    as "Default value" is preset on the product page.

For variants
    The property can be used to create the variants of a product with variants.
    LFS creates a variant for each combination of options. The variants and
    their options are managed on the :ref:`"Variants" tab of the product
    <products_management_variants>`.

.. note::

    A float field has the settings "Step type" and "Step" under "Step
    properties". They are stored, but the shop's filter does not use them at
    the moment. It always offers a range from the smallest to the largest value.

Local properties
================

Properties created on the :ref:`"Variants" tab <products_management_variants>`
of a single product are :ref:`local properties <local_properties_concepts>`.
They belong only to this product and are always select fields. They are used
only to create its variants and cannot be used for filtering.

See Also
========

* :ref:`Properties Management Interface <properties_management>`
* :ref:`Property Groups Management Interface <property_groups_management>`
* :ref:`Properties within the Product Management Interface <products_management_properties>`
* :doc:`/user/howtos/how_to_filters`
* :doc:`/user/howtos/how_to_variants`
* :doc:`/user/howtos/how_to_configurable_product`
* :ref:`Local properties <local_properties_concepts>`

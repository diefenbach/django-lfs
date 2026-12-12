.. index:: Property

.. _properties_concepts:

==========
Properties
==========

This section describes the concepts of properties.

Overview
========

Properties add data fields of your own to products, e.g. ``Color``, ``Size`` or ``Weight``. A property is created
once in the :ref:`Properties management interface <properties_management>` and can be used by any number of
products. Its value is entered per product.

Depending on how a property is set up, it is used for one or more of these purposes:

* to display information on the product page;
* to :ref:`filter <portlets_concepts_filter>` the products of a category;
* to let customers choose or enter a value on a :ref:`configurable product <products_concepts_configurable_product>`;
* to create the variants of a :ref:`product with variants <products_concepts_product_with_variants>`.

Property groups
===============

Products get their properties through property groups. A property group bundles properties, e.g. a group
``Clothes`` with the properties ``Color`` and ``Size``. A product belongs to any number of groups and has all their
properties; a property can belong to any number of groups.

The groups are managed in the :ref:`Property Groups management interface <property_groups_management>`: there you
add properties and products to a group and set the order in which its properties are shown. The groups of a single
product and the values of its properties are set on the :ref:`Properties tab of the product
<products_management_properties>`.

.. warning::

    A product's values of a property get lost when the product is removed from the group, the property is removed
    from the group, or the property or the group is deleted.

.. _properties_concepts_types:

Types
=====

Every property has one of three types. Changing the type of a property deletes all its values on products.

Text field
----------

The value is any text, without further meaning for LFS.

Float field
-----------

The value is a number. ``Min``, ``Max`` and ``Step`` limit the numbers a customer can enter on a configurable
product: the number must be between ``Min`` and ``Max`` and must be ``Min`` plus a multiple of ``Step`` (or
``Max``).

For example, with ``Min`` 1, ``Max`` 3 and ``Step`` 0.5 a customer can enter 1, 1.5, 2, 2.5 and 3.

``Decimal places`` sets how many decimals the number a customer entered shows in the cart and the order.

Select field
------------

The value is one of a list of options, e.g. ``red``, ``green`` and ``blue``. Every option has a name and a price;
the options are shown in the order in which they were added.

The price of an option matters only on a configurable product: ``Display price`` shows it next to the option, and
``Add price`` adds the price of the selected option to the price of the product.

Only select fields can be used for variants.

Uses
====

A property can serve several purposes at once. Each purpose is switched on with a checkbox of the property, and the
:ref:`Properties tab of the product <products_management_properties>` asks for the values it needs.

Display on product
    The property is shown with its value on the product page. The value is entered as a ``Displayed value``.
    Several values of a select field are shown in one line, separated by commas.

Filterable
    The property is offered in the :ref:`filter portlet <portlets_concepts_filter>` of a category. The value is
    entered as a ``Filter value``; for a select field you can select several options, so a product is found by each
    of them. The filter lists the values of text and select fields with the number of matching products. For a float
    field it offers a range (``From`` and ``To``), preset with the smallest and largest value in the category.

    The values of filterable properties of variants are taken over as filter values automatically.

Configurable
    On a configurable product the customer selects an option (select field) or enters a value (text or float field)
    before adding the product to the cart. If the property is ``Required``, the customer must do so. The value
    entered as ``Default value`` is preset on the product page.

For Variants
    The property can be used to create the variants of a product with variants: LFS creates a variant for each
    combination of options. The variants and the options they stand for are managed on the :ref:`Variants tab of
    the product <products_management_variants>`.

.. note::

    The settings ``Step type`` and ``Step`` under ``Step Properties`` of a float field are stored, but the filter
    of the shop does not use them at the moment: it always offers a range from the smallest to the largest value.

Local properties
================

Properties created on the :ref:`Variants tab <products_management_variants>` of a single product are
:ref:`local properties <local_properties_concepts>`. They belong only to this product, are always select fields and
are used only to create its variants; they cannot be used for filtering.

See Also
========

* :ref:`Properties Management Interface <properties_management>`
* :ref:`Property Groups Management Interface <property_groups_management>`
* :ref:`Properties within the Product Management Interface <products_management_properties>`
* :doc:`/user/howtos/how_to_filters`
* :doc:`/user/howtos/how_to_variants`
* :doc:`/user/howtos/how_to_configurable_product`
* :ref:`Local properties <local_properties_concepts>`

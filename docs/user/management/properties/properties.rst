.. index:: Property

.. _properties_management:

==========
Properties
==========

This section describes the management interface for properties (``Properties / Properties``).

On the left are all properties in alphabetical order, on the right the selected property with its tabs. Each
property in the list shows:

* its name and, when it differs, its title, which customers read. Properties with the same title, such as several
  sizes, are told apart by their name;
* its field type: ``Text``, ``Number`` or ``Select``;
* an icon for each use that is switched on: ``For Variants``, ``Filterable``, ``Configurable`` and ``Display on
  product`` (point at an icon to see its name);
* the number of property groups it is in and the number of products that have it through these groups, e.g.
  ``2 groups · 37 products``. A product in several of these groups counts once.

The search finds properties by name and title. The filter below it shows only the properties with one use, those of
one field type, or those without products: in no property group, or only in groups without products. Search and
filter stay while you move between properties and tabs.

Site Actions
============

Add Property
    Adds a property.

Delete Property
    Deletes the selected property, after a confirmation.

    .. warning::

        All values assigned to products for this property get lost, and so do the values of this property stored
        with the items of existing orders.

.. _properties_management_tabs:

Tabs
====

A property has these tabs, from left to right:

* :ref:`Data <properties_management_data>`, with the :ref:`field type <properties_management_field_type>`
* :ref:`Property Groups <properties_management_property_groups>`
* :ref:`Products <properties_management_products>`

.. _properties_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_property_data.png
   :alt: The Data tab of a property

Name
    The unique name of the property, used in the management interface to select it.

Title
    The title of the property, displayed to customers.

Unit
    The unit of the property, e.g. ``cm`` or ``kg``. It is displayed after the value; LFS does not calculate with
    it.

For Variants
    If checked, the property can be used to create variants. Only select fields can be used for variants.

Filterable
    If checked, the property is offered in the filter of the shop.

Configurable
    If checked, customers select or enter a value for the property on a configurable product.

Required
    If checked, customers must select or enter a value on a configurable product.

Display on product
    If checked, the property is displayed on the product page.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _properties_management_field_type:

Field Type
^^^^^^^^^^

The section ``Field Type`` of the ``Data`` tab:

Type
    ``Text field``, ``Float field`` (a number) or ``Select field``. See :ref:`Properties in general
    <properties_concepts_types>`. Changing the type deletes all values of the property on products.

Select field
    Options
        Shown once the property is saved as a select field. Add an option with its ``Name`` and ``Price`` and click
        ``Add``; change an option and click the save button of its row, or delete it with the trash button.

    Display price
        If checked, the price of an option is displayed next to it on a configurable product.

    Add price
        If checked, the price of the selected option is added to the price of a configurable product.

Float field
    Decimal places, Min, Max, Step
        The number of decimal places and the range and step of the values customers can enter.

    Step type
        ``Automatic``, ``Fixed step`` or ``Manual steps``. The setting is stored, but the filter of the shop does not
        use it, nor ``Step``: for a float field the filter always offers one range (``From`` and ``To``) from the
        smallest to the largest value.

The settings of the type chosen in ``Type`` are shown right away; they are stored when you save the property.

.. _properties_management_property_groups:

.. rst-class:: lfs-tab

Property Groups tab
-------------------

.. image:: /images/manage_property_property_groups.png
   :alt: The Property Groups tab of a property

The property groups the property belongs to. Click a group to manage it.

.. _properties_management_products:

.. rst-class:: lfs-tab

Products tab
------------

.. image:: /images/manage_property_products.png
   :alt: The Products tab of a property

The products that have the property through their property groups, each with these groups, and their number. More
products load while you scroll down. Click a product to manage it.

See also
=========

* :ref:`Properties in general <properties_concepts>`
* :ref:`Property Groups Management Interface <property_groups_management>`

.. index:: Property Group

.. _property_groups_management:

===============
Property Groups
===============

This section describes the management interface for property groups (``Properties / Property Groups``). A property
group bundles properties; products get the properties of the groups they belong to.

On the left are all property groups in alphabetical order, each with its number of properties and of products; on
the right the selected group with its tabs. The search finds groups by name. The filter below it shows only the
groups without products or those without properties. Search and filter stay while you move between groups and tabs.

Site Actions
============

Add Property Group
    Opens a dialog to add a property group with its ``Name``.

Delete Property Group
    Deletes the selected property group, after a confirmation.

    .. warning::

        All values assigned to products for the properties of this group get lost.

.. _property_groups_management_tabs:

Tabs
====

A property group has these tabs, from left to right:

* :ref:`Data <property_groups_management_data>`
* :ref:`Products <property_groups_management_products>`
* :ref:`Properties <property_groups_management_properties>`

.. _property_groups_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_property_group_data.png
   :alt: The Data tab of a property group

Name
    The unique name of the property group, used to assign it to products.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _property_groups_management_products:

.. rst-class:: lfs-tab

Products tab
------------

.. image:: /images/manage_property_group_products.png
   :alt: The Products tab of a property group: the products on the left, the products of the group on the right

This tab puts products into the group and takes them out: the products on the left, the products of the group on the
right. The products of the group get all its properties.

Select products
    Click a row to select it. Ctrl+click (Cmd+click on a Mac) adds a row to the selection or removes it from it;
    Shift+click selects all rows from the row clicked last to this one. A double click on a row opens the product.

Add products
    In the section ``Products`` (searchable by name or SKU, filtered by a category, which can be searched by name, and,
    with ``Only active products``, which is on at first, limited to active products; more products load as you scroll
    down) select the products and drag them into the products of the group on the right. They go to the top, marked
    ``New``.

Remove products
    Select products in ``Products of this property group`` and drag them to the products on the left. They go to the
    top of the products, marked ``Will be removed``.

Products of this property group
    The list is sorted by name. More products load as you scroll down, and the search above the list finds them by
    name or SKU.

Save
    Changes take effect only with ``Save``, which appears at the bottom as soon as something has changed; ``Cancel``
    brings back the stored products. Saving changes only the products you moved, also when not all products of the
    group have been loaded. When products are removed, ``Save`` first asks in a dialog that names each product and
    says whether it loses values (with many products, how many of them do); ``Save and remove`` saves, ``Cancel``
    goes back to the tab with the changes kept.

    .. warning::

        The values of the group's properties on the removed products get lost. This cannot be undone.

.. _property_groups_management_properties:

.. rst-class:: lfs-tab

Properties tab
--------------

.. image:: /images/manage_property_group_properties.png
   :alt: The Properties tab of a property group: the properties on the left, those of the group on the right

This tab puts properties into the group, sorts them and takes them out: the properties on the left, the properties
of the group on the right, in the order the shop shows them. Rows are selected as on the ``Products`` tab, and a
double click opens the property.

Add properties
    In the section ``Properties`` (searchable by name, filtered by type; more properties load as you scroll down)
    select the properties and drag them into the properties of the group, to the place where they belong (below the
    last row for the end). They are marked ``New``.

Sort properties
    Drag properties within ``Properties of this property group`` to their new place.

Remove properties
    Select properties in ``Properties of this property group`` and drag them to the properties on the left. They go
    to the top there, marked ``Will be removed``.

Save
    Changes take effect only with ``Save``; ``Cancel`` brings back the stored properties and their order. When
    properties are removed, ``Save`` first asks in a dialog that names each property with the number of products that
    lose their value for it; ``Save and remove`` saves, ``Cancel`` goes back to the tab with the changes kept.

    .. warning::

        The values of the removed properties on the group's products get lost. This cannot be undone.

The values of the properties are entered per product, on the :ref:`Properties tab of the product
<products_management_properties>`.

See also
========

* :ref:`Properties within Product Management Interface <products_management_properties>`

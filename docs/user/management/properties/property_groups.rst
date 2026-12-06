.. index:: Property Group

.. _property_groups_management:

===============
Property Groups
===============

This section describes the management interface for property groups (``Properties / Property Groups``). A property
group bundles properties; products get the properties of the groups they belong to.

Site Actions
============

Add Property Group
    Adds a property group.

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

Name
    The unique name of the property group, used to assign it to products.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _property_groups_management_products:

.. rst-class:: lfs-tab

Products tab
------------

The products of the group get all its properties.

Add products
    In the section ``Available Products`` (searchable by name, filtered by category) select the products
    and click ``Add to Property Group``.

Remove products
    In the section ``Assigned Products`` select the products and click ``Remove from Property Group``.

    .. warning::

        The values of the group's properties on these products get lost.

.. _property_groups_management_properties:

.. rst-class:: lfs-tab

Properties tab
--------------

Add properties
    In the section ``Available Properties`` (searchable by name, filtered by type) select the properties and click
    ``Add to Property Group``.

Sort properties
    Drag a property in the section ``Assigned Properties`` by its handle in the ``Sort`` column.

Remove properties
    In the section ``Assigned Properties`` select the properties and click ``Remove from Property Group``.

    .. warning::

        The values of the removed properties on the group's products get lost.

The values of the properties are entered per product, on the :ref:`Properties tab of the product
<products_management_properties>`.

See also
========

* :ref:`Properties within Product Management Interface <products_management_properties>`

.. index:: Property Group

.. _property_groups_management:

===============
Property Groups
===============

A property group bundles the properties that belong together, for example size and colour for all shirts. Products
get the properties of the groups they belong to. Property groups are added and changed under "Catalog" > "Property
groups".

On the left are all property groups in alphabetical order, each with its number of properties and of products. On
the right is the selected group with its tabs. The search finds groups by name. The filter below it shows only the
groups without products or those without properties. Search and filter stay while moving between groups and tabs.

Site Actions
============

Add property group
    Opens a dialog to add a property group with its "Name".

Delete property group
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
    The unique name of the property group. It is used to assign the group to products.

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

.. _property_groups_management_products:

.. rst-class:: lfs-tab

Products tab
------------

.. image:: /images/manage_property_group_products.png
   :alt: The Products tab of a property group: the products on the left, the products of the group on the right

This tab puts products into the group and takes them out. On the left are the products, on the right the products
of the group. The products of the group get all its properties.

Select products
    Click a row to select it. Ctrl+click (Cmd+click on a Mac) adds a row to the selection or removes it.
    Shift+click selects all rows from the row clicked last to this one. A double click on a row opens the product.

Add products
    The section "Products" on the left offers the products:

    - The search finds them by name or SKU.
    - A category filter limits them to one category. The categories can be searched by name.
    - "Only active products" limits them to active products. It is on at first.
    - More products load on scrolling down.

    Select products there and drag them into the products of the group on the right. They go to the top, marked
    "New".

Remove products
    Select products in "Products of this property group" and drag them to the products on the left. They go to the
    top of the products, marked "Will be removed".

Products of this property group
    The list is sorted by name. More products load on scrolling down. The search above the list finds them by name or
    SKU.

Save
    Changes take effect only with "Save", which appears at the bottom as soon as something has changed. "Cancel"
    brings back the stored products. Saving changes only the moved products, also when not all products of the
    group have been loaded.

    When products are removed, "Save" first asks in a dialog. The dialog names each product and says whether it
    loses values. With many products, it says how many of them do. "Save and remove" saves. "Cancel" goes back to
    the tab, and the changes are kept.

    .. warning::

        The values of the group's properties on the removed products get lost. This cannot be undone.

.. _property_groups_management_properties:

.. rst-class:: lfs-tab

Properties tab
--------------

.. image:: /images/manage_property_group_properties.png
   :alt: The Properties tab of a property group: the properties on the left, those of the group on the right

This tab puts properties into the group, sorts them and takes them out. On the left are the properties, on the
right the properties of the group, in the order the shop shows them. Rows are selected as on the "Products" tab. A
double click opens the property.

Add properties
    The section "Properties" on the left offers the properties. The search finds them by name, and a filter limits
    them by type. More properties load on scrolling down.

    Select properties there and drag them into the properties of the group, to the place where they belong. Drop
    them below the last row to add them at the end. They are marked "New".

Sort properties
    Drag properties within "Properties of this property group" to their new place.

Remove properties
    Select properties in "Properties of this property group" and drag them to the properties on the left. They go
    to the top there, marked "Will be removed".

Save
    Changes take effect only with "Save". "Cancel" brings back the stored properties and their order.

    When properties are removed, "Save" first asks in a dialog. The dialog names each property with the number of
    products that lose their value for it. "Save and remove" saves. "Cancel" goes back to the tab, and the changes
    are kept.

    .. warning::

        The values of the removed properties on the group's products get lost. This cannot be undone.

The values of the properties are entered per product, on the :ref:`Properties tab of the product
<products_management_properties>`.

See also
========

* :ref:`Properties within Product Management Interface <products_management_properties>`

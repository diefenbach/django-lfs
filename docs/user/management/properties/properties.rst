.. index:: Property

.. _properties_management:

==========
Properties
==========

Properties describe products, for example the colour or the size of a T-shirt. Customers filter by them, choose
them on a configurable product or read them on the product page. Variants are made from them as well. Properties
are added and changed under "Catalog" > "Properties".

On the left are all properties in alphabetical order. On the right is the selected property with its tabs. Each
property in the list shows:

* its name and, when it differs, its title, which customers read. Properties with the same title, such as several
  sizes, are told apart by their name.
* its field type: "Text", "Number" or "Select".
* an icon for each use that is switched on: "For variants", "Filterable", "Configurable" and "Display on product".
  Point at an icon to see its name.
* the number of property groups it is in, and the number of products that have it through these groups, e.g.
  ``2 groups · 37 products``. A product in several of these groups counts once.

The search finds properties by name and title. The filter below it shows only some properties:

- those with one use,
- those of one field type,
- those without products, that is in no property group or only in groups without products.

Search and filter stay while moving between properties and tabs.

Site Actions
============

Add property
    Adds a property.

Delete property
    Deletes the selected property, after a confirmation.

    .. warning::

        All values assigned to products for this property get lost. The same happens to the values of this property
        stored with the items of existing orders.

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
    The unique name of the property. The management interface uses it to select the property.

Title
    The title of the property, displayed to customers.

Unit
    The unit of the property, e.g. ``cm`` or ``kg``. It is displayed after the value. LFS does not calculate with it.

For variants
    If checked, the property can be used to create variants. Only select fields can be used for variants.

Google attribute
    What the values of the property are for Google, one of:

    * "Size"
    * "Color"
    * "Material"
    * "Pattern"
    * "None"

    LFS uses it to write the structured data (schema.org) of a product with variants. So Google learns that the
    variants differ by size, colour, material or pattern, and the value of each variant. A property with "None"
    only names the variant there. The title does not matter, so a property titled ``Abmessung (B x H)`` can be a
    size.

Filterable
    If checked, the property is offered in the filter of the shop.

Configurable
    If checked, customers select or enter a value for the property on a configurable product.

Required
    If checked, customers must select or enter a value on a configurable product.

Display on product
    If checked, the property is displayed on the product page.

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

.. _properties_management_field_type:

Field Type
^^^^^^^^^^

The section "Field type" of the "Data" tab:

Type
    One of:

    * "Text field"
    * "Float field": a number
    * "Select field"

    See :ref:`Properties in general
    <properties_concepts_types>`. Changing the type deletes all values of the property on products.

Select field
    Options
        Shown once the property is saved as a select field.

        - To add an option, type its "Name" and "Price" and click "Add", or press Enter. It is added at the end,
          marked "New".
        - Change the name or price of an option in its row. A price is rounded to cents.
        - The trash button marks an option "Will be deleted". Click it again ("Undo") to keep the option.

        Options are saved with the property's "Save". "Cancel" brings back the stored ones. When options are
        deleted, "Save" first asks in a dialog. The dialog names each option with the number of products that have
        it as their value. "Save and delete" saves.

        .. warning::

            Products lose the deleted options as their value. This cannot be undone.

    Display price
        If checked, the price of an option is displayed next to it on a configurable product.

    Add price
        If checked, the price of the selected option is added to the price of a configurable product.

Float field
    Decimal places, Min, Max, Step
        The number of decimal places, and the range and step of the values customers can enter.

    Step type
        One of "Automatic", "Fixed step" and "Manual steps". The setting is stored, but the filter of the shop uses neither
        it nor "Step". For a float field, the filter always offers one range ("From" and "To") from the smallest to
        the largest value.

The settings of the type chosen in "Type" are shown right away. They are stored when the property is saved.

.. _properties_management_property_groups:

.. rst-class:: lfs-tab

Property Groups tab
-------------------

.. image:: /images/manage_property_property_groups.png
   :alt: The Property Groups tab of a property

This tab puts the property into property groups and takes it out of them. On the left are the other property
groups, searchable by name. On the right are the groups of the property. Rows are selected as on the
:ref:`Products tab of a property group <property_groups_management_products>`. A double click opens the group.

Add to groups
    Drag groups from the left into the groups of the property. They are marked "New". In each of them the property
    comes last.

Remove from groups
    Drag groups of the property to the left. They are marked "Will be removed".

Save
    Changes take effect only with "Save". "Cancel" brings back the stored groups.

    When the property is removed from groups, "Save" first asks in a dialog. The dialog names each group with the
    number of products that lose their value for the property there. "Save and remove" saves.

    .. warning::

        The values of the property on the products of these groups get lost. This cannot be undone.

.. _properties_management_products:

.. rst-class:: lfs-tab

Products tab
------------

.. image:: /images/manage_property_products.png
   :alt: The Products tab of a property

The products that have the property through their property groups, each with these groups, and their number. More
products load on scrolling down. Click a product to open it.

See also
=========

* :ref:`Properties in general <properties_concepts>`
* :ref:`Property Groups Management Interface <property_groups_management>`

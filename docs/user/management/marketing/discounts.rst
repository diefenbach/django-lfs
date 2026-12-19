.. index:: Discount

.. _discounts_management:

=========
Discounts
=========

Discounts are price reductions the cart gets automatically when their criteria are met, for example 5 percent off from a
cart price of 100 €. They are added and changed under "Marketing" > "Discounts".

Site Actions
============

Add discount
    Adds a discount.

Delete discount
    Deletes the selected discount, after a confirmation. Its criteria are deleted as well.

.. _discounts_management_tabs:

Tabs
====

A discount has these tabs, from left to right:

* :ref:`Data <discounts_management_data>`
* :ref:`Criteria <discounts_management_criteria>`
* :ref:`Products <discounts_management_products>`

.. _discounts_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_discount_data.png
   :alt: The Data tab of a discount

Name
    The name of the discount, displayed to the customer as an item of the cart and the order.

Active
    Only active discounts are given.

Value
    The value of the discount, an amount or a percentage depending on "Type".

Type
    One of:

    - "Absolute": the value is an amount. If the discount is limited to products, the value is taken off each piece
      of these products.
    - "Percentage": the value is a percentage of the price of the products in the cart.

Tax
    The tax included in the discount (optional).

SKU
    The ID of the discount, e.g. for the accounting.

Sums up
    Whether the discount can be combined with other discounts and vouchers. LFS adds up all discounts and vouchers
    that sum up. It also takes the highest one that does not sum up. The customer gets the higher of the two.

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

.. _discounts_management_criteria:

.. rst-class:: lfs-tab

Criteria tab
------------

.. image:: /images/manage_discount_criteria.png
   :alt: The Criteria tab of a discount

The discount is given only if the cart meets all its criteria, e.g. a minimum cart price or a country. To add a
criterion:

#. Click "Add criterion".
#. Select the type, operator and value of the criterion.
#. Click "Save" at the bottom of the screen.

Values with several choices, such as countries, are ticked as checkboxes. Above a list of more than eight values, a
search field filters it.

Drag a row by its handle to change the order of the criteria. With the keyboard, focus the handle and press
``Alt`` and the up or down arrow.

The trash can marks a criterion "Will be deleted". Click it again to keep the criterion. Nothing changes before
"Save". "Cancel" discards all changes.

.. _discounts_management_products:

.. rst-class:: lfs-tab

Products tab
------------

.. image:: /images/manage_discount_products.png
   :alt: The Products tab of a discount: the products on the left, the products of the discount on the right

Without products the discount applies to the whole cart. With products it applies only to them. On the left are
the products, on the right the products of the discount.

Select products
    Click a row to select it. Ctrl+click (Cmd+click on a Mac) adds a row to the selection or removes it.
    Shift+click selects all rows from the row clicked last to this one. A double click on a row opens the product.

Add products
    The section "Products" on the left offers the products:

    - The search finds them by name or SKU.
    - A category filter limits them to one category. The categories can be searched by name.
    - "Only active products" limits them to active products. It is on at first.
    - More products load on scrolling down.

    Select products there and drag them into the products of the discount on the right, which are marked as the
    place to drop them. They go to the top, marked "New". Variants can be added too. They follow their product,
    indented under it, and show their options, e.g. ``Colour: Red``.

Remove products
    Select products in "Products of this discount" and drag them to the products on the left. They go to the top of
    the products, marked "Will be removed". While the discount has no products, or will have none after saving, a
    hint above the list says that it then applies to the whole cart.

Products of this discount
    The list is sorted by name. More products load on scrolling down. The search above the list finds them by name or
    SKU.

Save
    Changes take effect only with "Save", which appears at the bottom as soon as something has changed. "Cancel"
    brings back the stored products. Searching and scrolling either list keeps unsaved changes. Saving changes only
    the moved products, also when not all products of the discount have been loaded.

See Also
========

* :doc:`/user/concepts/criteria`

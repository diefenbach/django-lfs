.. index:: Discount

.. _discounts_management:

=========
Discounts
=========

This section describes the management interface for discounts (``Marketing / Discounts``): price reductions the
cart gets automatically when their criteria are met.

Site Actions
============

Add Discount
    Adds a discount.

Delete Discount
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
    The value of the discount, an amount or a percentage depending on ``Type``.

Type
    ``Absolute`` (an amount) or ``Percentage`` (of the price of the products in the cart).

Tax
    The tax included in the discount (optional).

SKU
    The id of the discount, e.g. for your accounting.

Sums up
    Whether the discount can be combined with other discounts and vouchers. LFS adds up all discounts and vouchers
    that sum up, takes the highest one that does not, and gives the higher of the two.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _discounts_management_criteria:

.. rst-class:: lfs-tab

Criteria tab
------------

.. image:: /images/manage_discount_criteria.png
   :alt: The Criteria tab of a discount

The discount is given only if the cart meets all its criteria, e.g. a minimum cart price or a country. Click ``Add
criterion``, select the type, operator and value of each criterion, and click ``Save`` at the bottom of the screen.
Values with several choices, such as countries, are ticked as checkboxes; above a list of more than eight values, a
search field filters it. Drag a row by its handle to change the order of the criteria; with the keyboard, focus the
handle and press ``Alt`` and the up or down arrow. The trash can marks a criterion ``Will be deleted`` (click it again
to keep it). Nothing changes before ``Save``; ``Cancel`` discards all changes.

.. _discounts_management_products:

.. rst-class:: lfs-tab

Products tab
------------

.. image:: /images/manage_discount_products.png
   :alt: The Products tab of a discount: the products on the left, the products of the discount on the right

Without products the discount applies to the whole cart. With products it applies only to them: the products on the
left, the products of the discount on the right.

Select products
    Click a row to select it. Ctrl+click (Cmd+click on a Mac) adds a row to the selection or removes it from it;
    Shift+click selects all rows from the row clicked last to this one. A double click on a row opens the product.

Add products
    In the section ``Products`` (searchable by name or SKU, filtered by a category, which can be searched by name, and,
    with ``Only active products``, which is on at first, limited to active products; more products load as you scroll
    down) select the products and drag them into the products of the discount on the right, which are marked as the
    place to drop them. They go to the top, marked ``New``. Variants can be added too; they follow their product,
    indented under it, and show their options, e.g. ``Colour: Red``.

Remove products
    Select products in ``Products of this discount`` and drag them to the products on the left. They go to the top of
    the products, marked ``Will be removed``. While the discount has no products, or will have none after saving, a
    hint above the list says that it then applies to the whole cart.

Products of this discount
    The list is sorted by name. More products load as you scroll down, and the search above the list finds them by
    name or SKU.

Save
    Changes take effect only with ``Save``, which appears at the bottom as soon as something has changed; ``Cancel``
    brings back the stored products. Searching and scrolling either list keeps unsaved changes. Saving changes only
    the products you moved, also when not all products of the discount have been loaded.

See Also
========

* :doc:`/user/concepts/criteria`

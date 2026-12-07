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
    Deletes the selected discount, after a confirmation.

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
Drag a row by its handle to change the order of the criteria; with the keyboard, focus the handle and press ``Alt``
and the up or down arrow. The trash can marks a criterion ``Will be removed`` (click it again to keep it). Nothing
changes before ``Save``; ``Cancel`` discards all changes.

.. _discounts_management_products:

.. rst-class:: lfs-tab

Products tab
------------

.. image:: /images/manage_discount_products.png
   :alt: The Products tab of a discount

Without products the discount applies to the whole cart. With products it applies only to them.

Add products
    In the section on the left (searchable by name, filtered by category and manufacturer) select the products and
    click ``Add to Discount``.

Remove products
    In the section ``Assigned Products`` select the products and click ``Remove from Discount``.

See Also
========

* :doc:`/user/concepts/criteria`

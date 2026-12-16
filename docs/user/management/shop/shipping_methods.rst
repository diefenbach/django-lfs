.. index:: Shipping Method

.. _shipping_methods_management:

================
Shipping methods
================

This section describes the management interface of shipping methods (``Shop / Shipping methods``).

On the left are all shipping methods in alphabetical order, on the right the selected shipping method with its tabs.

Site Actions
============

Add Shipping Method
    Opens a dialog to add a shipping method with its name.

Delete Shipping Method
    Deletes the selected shipping method, after a confirmation. Customers who had selected it get the default
    shipping method. Existing orders keep their shipping costs but no longer name the shipping method. Its criteria
    and its prices, with their criteria, are deleted as well.

.. _shipping_methods_management_tabs:

Tabs
====

A shipping method has these tabs, from left to right:

* :ref:`Data <shipping_methods_management_data>`
* :ref:`Criteria <shipping_methods_management_criteria>`
* :ref:`Prices <shipping_methods_management_prices>`

.. _shipping_methods_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_shipping_method_data.png
   :alt: The Data tab of a shipping method

Active
    Only active shipping methods are offered to customers.

Name
    The name of the shipping method, displayed to customers, e.g. in the cart and in the checkout.

Description
    A short description, displayed to customers in the checkout.

Note / Image
    A note and an image of the shipping method, for themes that display them; the default theme
    displays neither. Drop the image file on the upload area or click it to choose one; it is stored with ``Save``.

Tax
    The tax included in resp. added to the price.

Price
    The default price of the shipping method. The ``Prices`` tab can replace it (see below).

Delivery time
    The delivery time of the shipping method, see :doc:`delivery_times`.

Price Calculator
    Whether the price includes the tax (``Price includes tax``) or excludes it (``Price excludes tax``).

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _shipping_methods_management_criteria:

.. rst-class:: lfs-tab

Criteria tab
------------

.. image:: /images/howto_shipping_criteria.png
   :alt: The Criteria tab of a shipping method

The shipping method is offered to customers only if all its criteria are met, e.g. a country, a cart price, or a weight.
Click ``Add criterion``, select the type, operator and value of each criterion, and click ``Save`` at the bottom of the
screen. Values with several choices, such as countries, are ticked as checkboxes; above a list of more than eight
values, a search field filters it. Drag a row by its handle to change the order of the criteria; with the keyboard,
focus the handle and press ``Alt`` and the up or down arrow. The trash can marks a criterion ``Will be deleted`` (click
it again to keep it). Nothing changes before ``Save``; ``Cancel`` discards all changes.

Please see :ref:`How to manage shipping methods <how_to_shipping_method_criteria>` for examples.

.. _shipping_methods_management_prices:

.. rst-class:: lfs-tab

Prices tab
----------

.. image:: /images/howto_shipping_prices.png
   :alt: The Prices tab of a shipping method

Prices that replace the default price when their criteria are met. The first price (lowest ``Priority``) whose
criteria are all met applies; if none applies, the default price of the ``Data`` tab is taken.

* ``Add Price`` adds a row for a new price, marked ``New``, after the other prices. Enter its ``Price``; its
  ``Priority`` is filled in. Its trash button takes it out again.
* Change ``Priority`` and ``Price`` in the list. The trash button of a price marks it ``Will be deleted``; clicking it
  again takes the mark back.
* Nothing is stored before you click ``Save``, which appears as soon as something has changed: it stores the new and
  changed prices and deletes the marked ones in one go. ``Cancel`` discards all changes. A price must be a number of
  at least 0 and a priority a whole number; if a row is not, nothing is stored and the row shows the error.
* ``Edit Criteria`` opens the criteria of a price in a dialog, where they are edited and ordered as on the
  ``Criteria`` tab. ``Save criteria`` in the dialog stores the criteria at once and shows them beside the price; changes to
  the prices that are not saved yet stay on the page until you save them. ``Cancel`` discards the changes in the
  dialog. A new price gets criteria once it has been saved; a price marked ``Will be deleted`` cannot open its
  criteria. Deleting a price deletes its criteria as well.

Please see :ref:`How to manage shipping methods <how_to_shipping_method_prices>` for examples.

See also
========

* :ref:`General about shipping methods <shipping_methods_concepts>`
* :ref:`How to manage shipping methods <shipping_methods_howto>`
* :ref:`General about criteria <criteria_concepts>`

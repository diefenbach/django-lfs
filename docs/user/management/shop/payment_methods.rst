.. index:: Payment Method

.. _payment_methods_management:

================
Payment methods
================

This section describes the management interface of payment methods (``Shop / Payment methods``).

On the left are all payment methods in alphabetical order, on the right the selected payment method with its tabs.

Site Actions
============

Add Payment Method
    Opens a dialog to add a payment method with its name.

Delete Payment Method
    Deletes the selected payment method, after a confirmation. Customers who had selected it get the default
    payment method. Existing orders keep their payment costs but no longer name the payment method. Its criteria
    and its prices, with their criteria, are deleted as well.

.. _payment_methods_management_tabs:

Tabs
====

A payment method has these tabs, from left to right:

* :ref:`Data <payment_methods_management_data>`
* :ref:`Criteria <payment_methods_management_criteria>`
* :ref:`Prices <payment_methods_management_prices>`

.. _payment_methods_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_payment_method_data.png
   :alt: The Data tab of a payment method

Active
    Only active payment methods are offered to customers.

Name
    The name of the payment method, displayed to customers, e.g. in the cart and in the checkout.

Description
    A short description, displayed to customers in the checkout.

Note / Image
    A note and an image of the payment method, for themes that display them; the default theme
    displays neither. Drop the image file on the upload area or click it to choose one; it is stored with ``Save``.

Tax
    The tax included in the price.

Price
    The default price of the payment method. The ``Prices`` tab can replace it (see below).

Module
    The payment processor of an add-on, e.g. ``PayPal`` from lfs-paypal; the list comes from the setting
    ``LFS_PAYMENT_METHOD_PROCESSORS``. Leave it empty for payments without an online provider, like prepayment or
    cash on delivery.

Type
    Which fields the customer fills in in the checkout: ``Plain`` (none), ``Bank`` (bank account) or ``Credit
    Card``.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _payment_methods_management_criteria:

.. rst-class:: lfs-tab

Criteria tab
------------

.. image:: /images/manage_payment_method_criteria.png
   :alt: The Criteria tab of a payment method

The payment method is offered to customers only if all its criteria are met, e.g. a country, a cart price, or a weight.
Click ``Add criterion``, select the type, operator and value of each criterion, and click ``Save`` at the bottom of the
screen. Values with several choices, such as countries, are ticked as checkboxes; above a list of more than eight
values, a search field filters it. Drag a row by its handle to change the order of the criteria; with the keyboard,
focus the handle and press ``Alt`` and the up or down arrow. The trash can marks a criterion ``Will be removed`` (click
it again to keep it). Nothing changes before ``Save``; ``Cancel`` discards all changes.

Please see :ref:`How to manage payment methods <how_to_payment_method_criteria>` for examples.

.. _payment_methods_management_prices:

.. rst-class:: lfs-tab

Prices tab
----------

.. image:: /images/manage_payment_method_prices.png
   :alt: The Prices tab of a payment method

Prices that replace the default price when their criteria are met. The first price (lowest ``Priority``) whose
criteria are all met applies; if none applies, the default price of the ``Data`` tab is taken.

* ``Add Price`` adds a row for a new price, marked ``New``, after the other prices. Enter its ``Price``; its
  ``Priority`` is filled in. Its trash button takes it out again.
* Change ``Priority`` and ``Price`` in the list. The trash button of a price marks it ``Will be removed``; clicking it
  again takes the mark back.
* Nothing is stored before you click ``Save``, which appears as soon as something has changed: it stores the new and
  changed prices and deletes the marked ones in one go. ``Cancel`` discards all changes. A price must be a number of
  at least 0 and a priority a whole number; if a row is not, nothing is stored and the row shows the error.
* ``Edit Criteria`` opens the criteria of a price in a dialog, where they are edited and ordered as on the
  ``Criteria`` tab. ``Save criteria`` in the dialog stores the criteria at once and shows them beside the price; changes to
  the prices that are not saved yet stay on the page until you save them. ``Cancel`` discards the changes in the
  dialog. A new price gets criteria once it has been saved; a price marked ``Will be removed`` cannot open its
  criteria. Deleting a price deletes its criteria as well.

Please see :ref:`How to manage payment methods <how_to_payment_method_prices>` for examples.

See also
========

* :ref:`General about payment methods <payment_methods_concepts>`
* :ref:`How to manage payment methods <payment_methods_howto>`
* :ref:`General about criteria <criteria_concepts>`

.. index:: Payment Method

.. _payment_methods_management:

================
Payment methods
================

Payment methods are the ways customers pay, for example by PayPal, prepayment or invoice. Customers choose one in the
checkout. Payment methods are added and changed under "Shop" > "Payment methods".

On the left are all payment methods in alphabetical order. On the right is the selected payment method with its
tabs.

Site Actions
============

Add payment method
    Opens a dialog to add a payment method with its name.

Delete payment method
    Deletes the selected payment method, after a confirmation. Customers who had selected it get the default
    payment method. Existing orders keep their payment costs but no longer name the payment method. Its criteria
    and its prices are deleted as well, together with the criteria of the prices.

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
    A note and an image of the payment method, for themes that display them. The default theme displays neither.
    Drop the image file on the upload area, or click the area to choose a file. The image is stored with "Save".

Tax
    The tax included in the price.

Price
    The default price of the payment method. The "Prices" tab can replace it (see below).

Module
    The payment processor of an add-on, e.g. ``PayPal`` from lfs-paypal. The list comes from the setting
    ``LFS_PAYMENT_METHOD_PROCESSORS``. Leave it empty for payments without an online provider, like prepayment or
    cash on delivery.

Type
    Which fields the customer fills in during checkout:

    * "Plain": none
    * "Bank": a bank account
    * "Credit Card": a credit card

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

.. _payment_methods_management_criteria:

.. rst-class:: lfs-tab

Criteria tab
------------

.. image:: /images/manage_payment_method_criteria.png
   :alt: The Criteria tab of a payment method

The payment method is offered to customers only if all its criteria are met, e.g. a country, a cart price, or a
weight. To add a criterion:

#. Click "Add criterion".
#. Select the type, operator and value of the criterion.
#. Click "Save" at the bottom of the screen.

Values with several choices, such as countries, are ticked as checkboxes. Above a list of more than eight values, a
search field filters it.

Drag a row by its handle to change the order of the criteria. With the keyboard, focus the handle and press
``Alt`` and the up or down arrow.

The trash can marks a criterion "Will be deleted". Click it again to keep the criterion. Nothing changes before
"Save". "Cancel" discards all changes.

See :ref:`How to manage payment methods <how_to_payment_method_criteria>` for examples.

.. _payment_methods_management_prices:

.. rst-class:: lfs-tab

Prices tab
----------

.. image:: /images/manage_payment_method_prices.png
   :alt: The Prices tab of a payment method

Prices that replace the default price when their criteria are met. The first price whose criteria are all met
applies, starting with the lowest "Priority". If none applies, the default price of the "Data" tab is taken.

* "Add Price" adds a row for a new price after the other prices, marked "New". Enter its "Price"; its "Priority"
  is filled in. The trash button of the new row takes it out again.
* Change "Priority" and "Price" in the list. The trash button of a price marks it "Will be deleted". Clicking it
  again takes the mark back.
* Nothing is stored before clicking "Save", which appears as soon as something has changed. It stores the new and
  changed prices and deletes the marked ones in one go. "Cancel" discards all changes.
* A price must be a number of at least 0, and a priority a whole number. If a row breaks this rule, nothing is
  stored and the row shows the error.
* "Edit Criteria" opens the criteria of a price in a dialog. There they are edited and ordered as on the "Criteria"
  tab. "Save criteria" in the dialog stores the criteria at once and shows them beside the price. Unsaved changes to
  the prices stay on the page until they are saved. "Cancel" discards the changes in the dialog.
* A new price gets criteria once it has been saved. A price marked "Will be deleted" cannot open its criteria.
  Deleting a price deletes its criteria as well.

See :ref:`How to manage payment methods <how_to_payment_method_prices>` for examples.

See also
========

* :ref:`General about payment methods <payment_methods_concepts>`
* :ref:`How to manage payment methods <payment_methods_howto>`
* :ref:`General about criteria <criteria_concepts>`

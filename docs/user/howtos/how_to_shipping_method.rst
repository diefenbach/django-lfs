.. index:: Shipping Method

.. _shipping_methods_howto:

==============================
How To Manage Shipping Methods
==============================

This how-to adds a shipping method, restricts it with criteria and gives it a
second price. Parcels up to 30 kg cost 4.90. From a cart price of 50, shipping
is free.

Add the shipping method
=======================

#. Go to "Shop" / "Shipping methods" and click "Add shipping method".

#. Enter the "Name", for example ``Parcel``, and click "Add shipping method" in the dialog. The "Data" tab of the
   new shipping method opens.

#. Fill in the tab:

   * check "Active";
   * enter a "Description" for the checkout;
   * select the "Tax" and the "Delivery time";
   * enter the "Price" (``4.90``);
   * select the "Price calculator". It decides whether the price includes the tax.

#. Click "Save" at the bottom of the screen.

.. _how_to_shipping_method_criteria:

Restrict it with criteria
=========================

The shipping method is offered only if all its criteria are met. Here the
criterion is: the weight of all cart items is at most 30.

.. image:: /images/howto_shipping_criteria.png
   :alt: The Criteria tab of a shipping method with a weight criterion

#. Go to the "Criteria" tab and click "Add criterion". A new row appears.

#. Select the "Type" "Weight" and the "Operator" "Less than or equal to". Enter the "Value" ``30``.

#. Click "Save" at the bottom of the screen.

Further criteria are added the same way. Drag a row by its handle to change the
order. The trash can marks a criterion to be removed. All of it takes effect
with "Save".

The setting ``LFS_CRITERIA`` decides which types are offered: cart price,
combined length and girth, country, height, length, width, weight, shipping
method and payment method.

.. _how_to_shipping_method_prices:

Add a second price
==================

A shipping method can have more prices, each with its own criteria. The first
price whose criteria are all met replaces the price of the "Data" tab. The
first price is the one with the lowest "Priority". Here shipping is free from a
cart price of 50.

.. image:: /images/howto_shipping_prices.png
   :alt: The Prices tab of a shipping method with a free shipping price

#. Go to the "Prices" tab and click "Add Price". A new row appears.

#. Enter the "Price" ``0`` and the "Priority" ``10``, and click "Save".

#. Click "Edit Criteria" beside the price. A dialog opens.

   .. image:: /images/howto_shipping_price_criteria.png
      :alt: The dialog with the criteria of a price

#. Click "Add criterion". Select the "Type" "Cart Price" and the "Operator" "Greater than or equal to". Enter the
   "Value" ``50`` and click "Save".

The "Prices" tab now shows the criteria beside the price. A cart of 19.50 pays
4.90 for shipping, a cart of 79.00 pays nothing.

To delete a price with its criteria, click its trash button and then "Save".

See Also
========

* :ref:`Manage shipping methods <shipping_methods_management>`
* :ref:`Criteria in general <criteria_concepts>`

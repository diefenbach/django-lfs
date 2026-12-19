.. index:: Payment method

.. _payment_methods_howto:

=============================
How To Manage Payment Methods
=============================

Set up cash on delivery: only for customers in Germany, and with a
fee of 3.50.

Edit the payment method
=======================

``lfs_init`` has already created ``Cash on delivery``. Other payment methods are
added the same way with "Add payment method".

#. Go to "Shop" / "Payment methods" and select ``Cash on delivery``.

#. On the "Data" tab:

   * check "Active";
   * enter a "Description" for the checkout;
   * enter the "Price" ``3.50`` (the fee) and select its "Tax".

   Leave "Module" empty, because no online provider processes the payment. "Type" stays "Plain", so the checkout
   asks for no bank account or card.

#. Click "Save" at the bottom of the screen.

.. _how_to_payment_method_criteria:

Restrict it with criteria
=========================

The payment method is offered only if all its criteria are met. Here the
criterion is: the customer's country is Germany.

.. image:: /images/howto_payment_criteria.png
   :alt: The Criteria tab of a payment method with a country criterion

#. Go to the "Criteria" tab and click "Add criterion". A new row appears.

#. Select the "Type" "Country" and the "Operator" "Is selected". Select ``Germany`` in the list of values. The
   list offers the shipping countries of the shop. Germany must be one of them ("Shop" / "Shop settings", tab
   "Default Values", "Shipping countries").

#. Click "Save" at the bottom of the screen.

Further criteria are added the same way. Drag a row by its handle to change the
order. The trash can marks a criterion to be removed. All of it takes effect
with "Save".

.. _how_to_payment_method_prices:

Prices depending on criteria
============================

Like shipping methods, payment methods can have more prices, each with its own
criteria. An example is no fee from a cart price of 100. The "Prices" tab works
exactly like the one of shipping methods: see :ref:`the shipping how-to
<how_to_shipping_method_prices>`.

See Also
========

* :ref:`Manage payment methods <payment_methods_management>`
* :doc:`how_to_paypal`
* :ref:`Criteria in general <criteria_concepts>`

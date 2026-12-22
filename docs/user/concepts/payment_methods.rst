.. index:: Payment Method

.. _payment_methods_concepts:

===============
Payment Methods
===============

Overview
========

Payment methods are the ways customers pay in the shop, for example invoice,
cash on delivery or PayPal. A shop can have any number of them.

The customer chooses from all valid payment methods. A payment method is valid
if all of its :doc:`criteria <criteria>` are true. An example is cash on
delivery only for customers in Germany.

A payment method can have several prices, for example a fee that drops from a
certain cart price on. Each price has criteria of its own:

* A price is valid if all of its criteria are true.
* The first valid price is the current price of the payment method.
* If no price is valid, LFS takes the default price from the "Data" tab.

See Also
========

* :doc:`Payment Methods Management Interface </user/management/shop/payment_methods>`
* :doc:`/developer/howtos/how_to_add_own_payment_methods`
* :doc:`Criteria Concepts <criteria>`

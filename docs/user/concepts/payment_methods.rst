.. index:: Payment Method

.. _payment_methods_concepts:

===============
Payment Methods
===============

This section describes the concept of payment methods.

Overview
========

A shop can have any number of payment methods.

The customer can choose from all valid payment methods. A payment method is
valid if all of its :doc:`criteria <criteria>` are true.

A payment method can have several prices. Like the payment method itself, each
price depends on criteria. The first valid price is the current price of the
payment method. A price is valid if all of its criteria are true. If no price
is valid, LFS takes the default price from the "Data" tab.

See Also
========

* :doc:`Payment Methods Management Interface </user/management/shop/payment_methods>`
* :doc:`/developer/howtos/how_to_add_own_payment_methods`
* :doc:`Criteria Concepts <criteria>`

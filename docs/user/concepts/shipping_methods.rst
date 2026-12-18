.. index:: Shipping Methods

.. _shipping_methods_concepts:

================
Shipping Methods
================

This section describes the concept of shipping methods.

Overview
========

A shop can have any number of :doc:`shipping methods
</user/howtos/how_to_shipping_method>`.

The customer can choose from all *valid* shipping methods. A shipping method is
valid if all of its :doc:`criteria <criteria>` are true.

A shipping method can have several prices. As with payment methods, each price
depends on criteria. The first valid price is the current price of the shipping
method. A price is valid if all of its criteria are true. If no price is valid,
LFS takes the default price from the "Data" tab.

Each shipping method also has a :doc:`delivery time
</user/concepts/delivery_times>`. It states how long the delivery takes when
the customer selects this shipping method.

See also
========

* :doc:`Shipping Method Management Interface </user/management/shop/shipping_methods>`
* :doc:`Delivery Time Concepts </user/concepts/delivery_times>`
* :doc:`Criteria Concepts <criteria>`

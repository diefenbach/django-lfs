.. index:: Delivery time

.. _delivery_times_concepts:

==============
Delivery Times
==============

This section describes the concepts of delivery times.

Overview
========

LFS calculates the delivery times of single products and of the cart
automatically. Delivery times are :doc:`managed centrally
</user/management/shop/delivery_times>` and :doc:`assigned to shipping methods
</user/management/shop/shipping_methods>`.

So a delivery time generally depends on the customer's first valid or selected
shipping method. A product can override this explicitly (see below).

Products
========

A product's own :ref:`manual delivery time <products_management_stock>` always
wins.

Otherwise the product page shows the delivery time of the first valid shipping
method for the product and the customer. A shipping method is valid if all of
its :doc:`criteria </user/concepts/criteria>` are true.

Cart
====

The cart and the checkout page show the delivery time of the whole cart. LFS
determines the delivery time of each product in the cart and takes the maximum.

For each product, LFS proceeds as follows:

#. If the product has a manual delivery time, LFS takes it.
#. Otherwise, if the shipping method the customer has selected is valid for the
   product, LFS takes the delivery time of this shipping method.
#. Otherwise LFS takes the delivery time of the default shipping method. This is
   the first valid shipping method.

So the result can differ from the delivery time of the selected shipping
method.

Default delivery time
=====================

Sometimes none of these shipping methods has a delivery time. Then LFS uses the
shop's default delivery time: "Delivery time" on the "Default Values" tab of the
shop settings. If that is empty too, LFS uses 1-2 days. This applies to the
product page and to the cart.

Miscellaneous
=============

The :ref:`internal delivery time <products_management_stock>` can be added to
the delivery time for the customer. It is the time the shop owner needs to
order the product.

See also
========

* :doc:`Delivery Times Management </user/management/shop/delivery_times>`
* :doc:`Shipping Method Management Interface </user/management/shop/shipping_methods>`
* :ref:`Product Management Interface - Stock Data <products_management_stock>`
* :doc:`Criteria concepts </user/concepts/criteria>`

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

The product page shows the delivery time of the product. To get it, LFS
determines the first valid shipping method for the product and the customer. A
shipping method is valid if all of its :doc:`criteria </user/concepts/criteria>`
are true. LFS takes the delivery time assigned to this shipping method.

A single product can override this with a :ref:`manual delivery time
<products_management_stock>`.

Cart
====

The cart and the checkout page show the delivery time of the whole cart. LFS
takes the shipping method the customer has currently selected. Based on it, LFS
calculates the maximum delivery time of all products in the cart.

The result can differ from the delivery time of the selected shipping method:

* the manual delivery times of products count here too;
* if the selected shipping method is not valid for a product in the cart, LFS
  uses the default delivery time.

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

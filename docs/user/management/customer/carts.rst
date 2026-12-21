.. index:: Cart, Carts

=====
Carts
=====

A cart holds the products a customer has picked in the shop. "Sales" > "Carts" shows the carts that have not (yet)
become orders.

List
====

.. image:: /images/manage_carts.png
   :alt: The list of carts

The list shows the carts, the last modified first, with these columns:

* "Cart ID"
* "Customer", or "Anonymous"
* "Products"
* "Items"
* "Total"
* "Modified"

Click a column heading to sort by it. Click a cart to see its details. A cart is deleted on
its page (see :doc:`/user/management/lists`).

The number beside the heading counts all carts the filter finds. More carts load on scrolling down.

Filter
    Filter by the customer's name (first, last or user name). Filter by the day of the last change with "Modified
    from" and "Modified until", or with the buttons "Today", "Week" and "Month". Click "Apply" to filter and "Reset"
    to show all carts again.

Details
=======

.. image:: /images/manage_cart.png
   :alt: The detail page of a cart

The list on the left shows the carts of the filter, starting with those around the open cart, which is marked.
More carts load on scrolling down. "Load previous" shows the carts before them.

The detail page of a cart shows its customer and its items with product, quantity, price and total.

Carts
    "Carts" in the heading leads back to the list.

Delete cart
    Deletes the cart with all its items, after a confirmation.

.. note::

    The management command ``cleanup_carts`` removes carts that have not been changed for 7 days, see
    :doc:`/developer/management_commands`.

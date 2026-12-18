.. index:: Cart, Carts

=====
Carts
=====

This section describes the management interface for carts (``Customers / Carts``): the carts of customers that
have not (yet) become orders.

List
====

.. image:: /images/manage_carts.png
   :alt: The list of carts

The list shows the carts with ``Cart ID``, ``Customer`` (or ``Anonymous``), ``Products``, ``Items``, ``Total`` and
``Modified``, the last modified first. Click a column heading to sort by it, and a cart to see its details; you
delete a cart on its page (see :doc:`/user/management/lists`).

The number beside the heading counts all carts the filter finds. More carts load while you scroll down.

Filter
    Filter by the customer's name (first, last or user name) and by the day of the last change with ``Modified
    from`` and ``Modified until`` or the buttons ``Today``,
    ``Week`` and ``Month``. Click ``Apply`` to filter and ``Reset`` to show all carts again.

Details
=======

.. image:: /images/manage_cart.png
   :alt: The detail page of a cart

The list on the left shows the carts of the filter, starting with those around the open cart, which is
marked. More carts load while you scroll down; ``Load previous`` shows those before them.

The detail page of a cart shows its customer and its items with product, quantity, price and total.

All Carts
    Back to the list.

Delete Cart
    Deletes the cart with all its items, after a confirmation.

.. note::

    Carts that have not been changed for 7 days are removed by the management command ``cleanup_carts``, see
    :doc:`/developer/management_commands`.

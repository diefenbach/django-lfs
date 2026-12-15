.. index:: Customer, Shipping Address, Invoice Address

=========
Customers
=========

This section describes the management interface for customers (``Customers / Customers``). LFS creates a customer
for every visitor who puts something into the cart; registered customers have a user account.

List
====

.. image:: /images/manage_customers.png
   :alt: The list of customers

The list shows the customers with ``ID``, ``Customer``, ``Email``, number of ``Orders``, ``Cart total`` and ``Date
Joined``, the newest first. Click a column heading to sort by it, and a customer to see the details (see
:doc:`/user/management/lists`).

The number beside the heading counts all customers the filter finds. More customers load while you scroll down.

Filter
    Filter by name (first or last name of the customer's addresses) and by the day the customer registered with
    ``Registered from`` and ``Registered until`` or the buttons ``Today``, ``Week`` and ``Month``. The date filter
    only finds registered customers: guests have no registration date. Click ``Apply`` to filter and ``Reset`` to
    show all customers again.

Details
=======

.. image:: /images/manage_customer.png
   :alt: The detail page of a customer

The list on the left shows the customers of the filter, starting with those around the open customer, which is
marked. More customers load while you scroll down; ``Load previous`` shows those before them.

The detail page of a customer shows:

* Customer information: name, e-mail, user account.
* Shipping and invoice address.
* The orders of the customer; click one to open it.
* The current cart with its items, if there is one.

``All Customers`` leads back to the list.

.. note::

    Customers who did not register and have neither a cart nor an order are removed by the management command
    ``cleanup_customers``, see :doc:`/developer/management_commands`.

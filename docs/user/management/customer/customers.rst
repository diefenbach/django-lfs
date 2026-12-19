.. index:: Customer, Shipping Address, Invoice Address

=========
Customers
=========

Customers are the people who shop in the shop. LFS creates a customer for every visitor who puts something into the
cart. Registered customers have a user account. Under "Sales" > "Customers", each customer can be looked up with
addresses, orders and cart.

List
====

.. image:: /images/manage_customers.png
   :alt: The list of customers

The list shows the customers, the newest first, with these columns:

* "ID"
* "Customer"
* "Email"
* "Orders", the number of orders
* "Cart total"
* "Date joined"

Click a column heading to sort by it. Click a customer to see the details (see
:doc:`/user/management/lists`).

The number beside the heading counts all customers the filter finds. More customers load on scrolling down.

Filter
    Filter by name, that is the first or last name of the customer's addresses. Filter by the day the customer
    registered with "Registered from" and "Registered until", or with the buttons "Today", "Week" and "Month". The
    date filter only finds registered customers, because guests have no registration date. Click "Apply" to filter
    and "Reset" to show all customers again.

Details
=======

.. image:: /images/manage_customer.png
   :alt: The detail page of a customer

The list on the left shows the customers of the filter, starting with those around the open customer, which is
marked. More customers load on scrolling down. "Load previous" shows the customers before them.

The detail page of a customer shows:

* Customer information: name, e-mail, user account.
* Shipping and invoice address.
* The orders of the customer. Click one to open it.
* The current cart with its items, if there is one.

"Customers" in the heading leads back to the list.

.. note::

    The management command ``cleanup_customers`` removes customers who did not register and have neither a cart nor
    an order, see :doc:`/developer/management_commands`.

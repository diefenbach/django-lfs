.. index:: Order, Orders

======
Orders
======

Every purchase in the shop becomes an order. Under "Sales" > "Orders", the orders are checked, their state is
changed and the confirmation is sent again.

List
====

.. image:: /images/manage_orders.png
   :alt: The list of orders with the filter on the left

The list shows all orders, the newest first, with these columns:

* "Order number"
* "Customer"
* "Created"
* "Total"
* "State"

Click a column heading to sort by it. Click an order to see its details (see :doc:`/user/management/lists`).

The management interface shows an order by its order number. This is the number the customer knows from the order
mail. It appears in these places:

* the lists
* the breadcrumb
* the dialogs
* the dashboard
* the rating mails
* the customer's page

An order from before order numbers existed has none. It is shown by its internal ID instead, also without
``#``.

The number beside the heading counts all orders the filter finds. More orders load on scrolling down.

Filter
    Filter the orders by:

    * customer name (first or last name) or order number
    * "State"
    * payment method
    * the day an order was created, with "Created from" and "Created until", or with the buttons "Today", "Week"
      and "Month"

    The state "Open orders" shows the orders that still need work:

    * "Submitted"
    * "Paid"
    * "Prepared"
    * "Payment failed"
    * "Payment flagged"

    Click "Apply" to filter and "Reset" to show all orders again.

Details
=======

.. image:: /images/manage_order.png
   :alt: The detail page of an order

The list on the left shows the orders of the filter, starting with those around the open order, which is marked.
More orders load on scrolling down. "Load previous" shows the orders before them.

The detail page of an order shows:

* General information: number, customer, e-mail, phone, date, state, total.
* Addresses & methods: shipping and invoice address, shipping and payment method, and for direct debit the bank
  account.
* Order items with image, SKU, name, amount, price, VAT and total, and a voucher if one was used.
* The message the customer wrote during checkout, if any, and for PayPal the transaction ID.

Actions
-------

Orders
    "Orders" in the heading leads back to the list.

Change state
    Select the new "State" and click "Change". The states are:

    * "Submitted"
    * "Paid"
    * "Prepared"
    * "Sent"
    * "Closed"
    * "Canceled"
    * "Payment failed"
    * "Payment flagged"

Resend order
    Sends the order confirmation to the customer again. A dialog shows the address it goes to. The mail is sent only
    after clicking "Send again" there. "Cancel" sends nothing.

Delete order
    Deletes the order, after a confirmation.

.. index:: Back-in-stock notifications

.. _back_in_stock_management:

===========================
Back-in-stock notifications
===========================

Here you see the customers who wait for a product (``Marketing / Back-in-stock notifications``).

On the page of a product that is not deliverable, the shop shows a form instead of the cart button: the customer
enters an e-mail address and gets a mail with a link to a page where they confirm it with a button (double
opt-in). An address that is confirmed for the product already gets a mail instead that it is on the list, with
the link to cancel; the shop answers the same in both cases, so nobody learns from the form whether an address is
subscribed. As soon as the product is active
and deliverable again, every confirmed address gets one mail with a link to the product, and LFS deletes the
notification. A notification made on a variant's page belongs to that variant. The confirmation mail and the
confirmation page carry a link to a page where the customer cancels the notification with a button. Only the buttons
confirm and cancel: programs that open the links of a mail to check them, as some mail servers do, change nothing.

The list shows each notification, the newest first:

Product
    The product the customer waits for; a click opens it.

E-mail
    The customer's address.

Created
    When the customer sent the form.

Confirmed
    When the customer confirmed with the button behind the link of the confirmation mail, or ``Not confirmed``. Only confirmed notifications
    get the mail. Unconfirmed ones are deleted after seven days by the command ``cleanup_back_in_stock`` (see
    :ref:`management_commands`).

Delete
    Click the trash can and confirm: the customer gets no mail for this product.

The dashboard's tile ``Waiting for products`` shows how many confirmed notifications wait and for which products
(see :ref:`dashboard_management`).

You switch the notifications on and off in the shop's preferences (see :ref:`preferences_shop`). While they are off,
products show no form and no mail goes out; the stored notifications wait until you switch them on again.

.. note::

    The shop stores the customers' e-mail addresses. Describe this in your privacy policy, and enter the page of
    the privacy policy in the preferences, so the form links to it.

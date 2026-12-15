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
and deliverable again, every confirmed address gets one mail with a link to the product, and LFS marks the
notification as notified; it gets no further mail. An address whose notification was notified starts over when the
customer sends the form again: it gets a new confirmation mail. A notification made on a variant's page belongs to that variant. The confirmation mail and the
confirmation page carry a link to a page where the customer cancels the notification with a button. Only the buttons
confirm and cancel: programs that open the links of a mail to check them, as some mail servers do, change nothing.

The sidebar holds

Filter
    Search the product name (also a variant's by its product's) and the e-mail address, and choose a state:
    ``Waiting`` (confirmed, not yet notified), ``Unconfirmed`` or ``Notified``. ``Apply`` keeps the filter until you
    click ``Reset``.

Back-in-stock notifications
    Whether the notifications are switched on (``On``) or off (``Off``); ``Shop settings`` leads to the preferences
    where you switch them.

The list shows each notification, the newest first; click a column heading to sort by it (see
:doc:`/user/management/lists`):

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

Notified
    When the shop sent the mail that the product is deliverable again; ``–`` while the notification waits. Notified
    notifications are deleted 30 days after the mail by the command ``cleanup_back_in_stock``.

Delete
    Click the trash can and confirm: the customer gets no mail for this product.

The dashboard's tile ``Waiting for products`` shows how many confirmed notifications wait for their mail and for which products
(see :ref:`dashboard_management`).

You switch the notifications on and off in the shop's preferences (see :ref:`preferences_shop`). While they are off,
products show no form and no mail goes out; the stored notifications wait until you switch them on again.

.. note::

    The shop stores the customers' e-mail addresses. Describe this in your privacy policy, and enter the page of
    the privacy policy in the preferences, so the form links to it. How long the addresses are kept, for the privacy
    policy: an unconfirmed address 7 days, a confirmed one until the product is deliverable again and then 30 days
    after the mail; the customer deletes it at any time with the link in the mails. This needs
    ``cleanup_back_in_stock`` or ``lfs_cleanup`` in the cron jobs (see :ref:`management_commands`).

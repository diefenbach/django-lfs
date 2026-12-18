.. index:: Reviews; Mails

.. _rating_mails_management:

============
Rating Mails
============

.. image:: /images/manage_rating_mails.png
   :alt: The rating mails page

Here you invite customers to review the products they bought (``Marketing / Rating mails``).

An order is due for a rating mail when it has been in one of the ``Rating mail order states`` (``Closed`` unless you
choose others) for the ``Rating mail delay`` (14 days unless you change it) and has not yet got a rating mail. Orders
whose state changed longer ago than the ``Rating mail maximum age`` (60 days) never get one. You set all three in the
shop's preferences (see :ref:`preferences_shop`). The mail contains links to a
review form for every product of the order. LFS remembers which orders got a mail, so each order gets only one.

The page has two tabs:

``Waiting``
    The orders without a rating mail, the earliest due first, with order number, the date and time of the order's
    last change of state (``State changed``), the date and time the mail is due (``Due on``, the ``Rating mail
    delay`` later; ``now`` for the orders that are due), customer, e-mail address and total. Only the orders shown as
    ``now`` get a mail when you send; the others wait until they are due.

``Sent``
    The rating mails sent, the newest first, with the time they were sent, the order number, the customer and the total.
    Click a column heading to sort by it (see :doc:`/user/management/lists`).
    A star in the ``Review`` column shows that the customer wrote a review after the mail (with the same e-mail
    address); click it to open the review.

Both lists load further entries while you scroll; a click on a row opens its order.

Sending
    In the sidebar. Choose the options and click ``Send rating mails``; the button names the number of due orders
    and is disabled when there are none:

    Test
        The mails go **only** to the notification e-mail addresses of the shop; the orders stay due. Off by default.

    Copy to the shop
        The mails go to the customers, and a copy of each to the notification e-mail addresses. Off by default.

    While the mails go out, the button shows ``Sending…``. Afterwards the page shows the orders that got a mail, and
    the list of waiting orders without them, without loading the page again. Reloading the page sends nothing again.

    When the mail server refuses some mails (for example because the provider limits the number of outgoing mails),
    a warning says how many mails were sent and how many could not be sent. The orders whose mail could not be sent
    stay due and get their mail with the next sending.

Settings
    In the sidebar, below ``Sending``. Shows the shop's ``Rating mail delay``, ``Rating mail maximum age`` and
    ``Rating mail order states`` (``none, no mails are sent`` when no state is chosen). ``Change settings`` opens
    the shop's preferences at these fields.

To send the due mails every day without opening this page, run the command ``lfs_send_rating_mails`` by cron (see
:ref:`management_commands`). It sends the mails as the button does without ``Test``, but without a copy to the shop, unless the command is given
``--bcc``. The command and the button can run at the same time: no order gets its mail twice.

The dashboard's tile ``Due rating mails`` shows how many orders are due, how many mails went out today and when the
last one went out (see :ref:`dashboard_management`).

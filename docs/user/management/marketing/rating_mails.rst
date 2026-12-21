.. index:: Reviews; Mails

.. _rating_mails_management:

============
Rating Mails
============

.. image:: /images/manage_rating_mails.png
   :alt: The rating mails page

Rating mails ask customers, some days after their order, to review the products they bought. Under "Sales" >
"Rating mails", these mails are sent and looked up.

An order is due for a rating mail when both are true:

- It has been in one of the "Rating mail order states" for the "Rating mail delay (days)". The defaults are
  "Closed" and 14 days.
- It has not got a rating mail yet.

Orders whose state changed longer ago than the "Rating mail maximum age (days)" (60 days) never get one. All three
are set in the shop's preferences (see :ref:`preferences_shop`).

The mail contains links to a review form for every product of the order. LFS remembers which orders got a mail, so
each order gets only one.

The page has two tabs:

"Waiting"
    The orders without a rating mail, the earliest due first. Each row shows:

    - the order number,
    - "Status changed": the date and time of the order's last change of state,
    - "Due on": the date and time the mail is due. This is the "Rating mail delay (days)" later, or "now" for the
      orders that are due.
    - customer, e-mail address and total.

    Only the orders shown as "now" get a mail on sending. The others wait until they are due.

"Sent"
    The rating mails sent, the newest first. Each row shows:

    - "Sent at": the time the mail was sent,
    - the order number,
    - "Created": the date and time the order was placed,
    - customer, e-mail address and total.

    Click a column heading to sort by it (see :doc:`/user/management/lists`). A star in the "Review" column
    shows that the customer wrote a review after the mail, with the same e-mail address. Click the star to open the
    review.

Both lists load further entries on scrolling. A click on a row opens its order.

Sending
    In the sidebar. Choose the options and click "Send rating mails". The button shows the number of due orders and
    is disabled when there are none.

    Test
        The mails go **only** to the notification e-mail addresses of the shop. The orders stay due. Off by
        default.

    Copy to the shop
        The mails go to the customers, and a copy of each goes to the notification e-mail addresses. Off by default.

    While the mails go out, the button shows "Sending…". Afterwards the page shows the orders that got a mail, and
    the list of waiting orders without them. The page does not load again. Reloading the page sends nothing again.

    The mail server may refuse some mails, for example because the provider limits the number of outgoing mails.
    Then a warning says how many mails were sent and how many could not be sent. The orders whose mail could not be
    sent stay due and get their mail with the next sending.

Settings
    In the sidebar, below "Sending". Shows the shop's settings for rating mails:

    - "Delay"
    - "Maximum age"
    - "Order states"

    "Order states" shows "none, no mails are sent" when no state is chosen. "Change settings" opens the
    shop's preferences at these fields.

To send the due mails every day without opening this page, run the command ``lfs_send_rating_mails`` by cron (see
:ref:`management_commands`). It sends the mails like the button without "Test". It sends no copy to the shop,
unless the command is given ``--bcc``. The command and the button can run at the same time; no order gets its mail
twice.

The dashboard's tile "Due rating mails" shows how many orders are due, how many mails went out today and when the
last one went out (see :ref:`dashboard_management`).

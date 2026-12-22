.. index:: Back-in-stock notifications

.. _back_in_stock_management:

===========================
Back-in-stock notifications
===========================

When a product is sold out, customers can ask for a mail as soon as it is back. "Marketing" > "Back-in-stock
notifications" shows the customers who wait for a product.

How it works in the shop:

- On the page of a product that is not deliverable, the shop shows a form instead of the cart button. The customer
  enters an e-mail address there.
- The customer gets a mail with a link to a page with a button to confirm the address (double opt-in).
- An address that is already confirmed for the product gets a different mail instead: it says that the address is on
  the list and has the link to cancel. The shop answers the same in both cases. So nobody learns from the form
  whether an address is subscribed.
- As soon as the product is active and deliverable again, every confirmed address gets one mail with a link to the
  product. LFS marks the notification as notified, and it gets no further mail.
- An address whose notification was notified starts over when the customer sends the form again. It gets a new
  confirmation mail.

A notification made on a variant's page belongs to that variant. The confirmation mail and the confirmation page
carry a link to a page where the customer cancels the notification with a button. Only the buttons confirm and
cancel. Some mail servers open the links of a mail to check them; such programs change nothing.

The sidebar holds:

Filter
    Search the product name and the e-mail address. A variant is also found by its product's name. Choose a state:

    - "Waiting": confirmed, not yet notified
    - "Unconfirmed"
    - "Notified"

    "Apply" keeps the filter until "Reset" is
    clicked.

Back-in-stock notifications
    Shows "On" or "Off": whether the notifications are switched on. "Shop settings" leads to the preferences where
    they are switched.

The list shows each notification, the newest first. Click a column heading to sort by it (see
:doc:`/user/management/lists`). The columns are:

Product
    The product the customer waits for. A click opens it.

Email
    The customer's address.

Created
    When the customer sent the form.

Confirmed
    When the customer confirmed with the button behind the link of the confirmation mail, or "Not confirmed". Only
    confirmed notifications get the mail. The command ``cleanup_back_in_stock`` deletes unconfirmed ones after seven
    days (see :ref:`management_commands`).

Notified
    When the shop sent the mail that the product is deliverable again. It shows ``–`` while the notification waits.
    The command ``cleanup_back_in_stock`` deletes notified notifications 30 days after the mail.

Delete
    Click the trash can and confirm. The customer then gets no mail for this product.

The dashboard's tile "Waiting for products" shows how many confirmed notifications wait for their mail, and for which
products (see :ref:`dashboard_management`).

The notifications are switched on and off in the shop's preferences (see :ref:`preferences_shop`). While they are
off, products show no form and no mail goes out. The stored notifications wait until they are switched on again.

.. note::

    The shop stores the customers' e-mail addresses. Describe this in the privacy policy. Enter the page of the
    privacy policy in the preferences, so the form links to it.

    For the privacy policy, the addresses are kept this long:

    - an unconfirmed address 7 days,
    - a confirmed address until the product is deliverable again, and then 30 days after the mail.

    The link in each mail deletes the address at once. Deleting after the retention periods needs
    ``cleanup_back_in_stock`` or ``lfs_cleanup`` in the cron jobs (see :ref:`management_commands`).

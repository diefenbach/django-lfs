.. index:: Voucher, Voucher Group

.. _vouchers_management:

========
Vouchers
========

This section describes the management interface for vouchers (``Marketing / Voucher groups``). Vouchers are created in
voucher groups, e.g. one group per campaign.

Site actions
============

Add Voucher Group
    Adds a voucher group.

Delete Voucher Group
    Deletes the selected voucher group with its vouchers, after a confirmation.

.. _vouchers_management_tabs:

Tabs
====

A voucher group has these tabs, from left to right:

* :ref:`Data <vouchers_management_data>`
* :ref:`Vouchers <vouchers_management_vouchers>`
* :ref:`Options <vouchers_management_options>`

.. _vouchers_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_voucher_group_data.png
   :alt: The Data tab of a voucher group

Name
    The name of the voucher group, for internal use only.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _vouchers_management_vouchers:

.. rst-class:: lfs-tab

Vouchers tab
------------

.. image:: /images/manage_voucher_group_vouchers.png
   :alt: The Vouchers tab of a voucher group

Add New Vouchers
    Fill in the form and click ``Add vouchers``:

    Quantity
        How many vouchers to create.

    Value
        The value of each voucher, an amount or a percentage depending on ``Type``, with at most two decimal places.

    Start date / End date
        The period in which the vouchers can be redeemed.

    Type
        ``Absolute`` or ``Percentage``.

    Effective from
        The minimum price of the products in the cart (without shipping and payment) from which the vouchers can be
        redeemed, with at most two decimal places.

    Tax
        The tax of the vouchers; leave it empty if you do not know it.

    Limit
        How often each voucher can be redeemed; ``0`` means without limit.

    Sums up
        Whether the vouchers can be combined with discounts. LFS adds up all discounts and vouchers that sum up,
        takes the highest one that does not, and gives the higher of the two.

Existing Vouchers
    Lists the vouchers of the group. Search them by number and filter them by usage (``All vouchers``, ``Used
    vouchers``, ``Unused vouchers``); select vouchers and click ``Delete selected vouchers`` to delete them. A
    dialog says how many vouchers will be deleted and how many of them have already been used; they are deleted
    only when you click ``Delete selected vouchers`` there, ``Cancel`` keeps them.

    The list has these columns:

    Number
        The number the customer enters in the cart.

    Kind / Value
        ``Absolute`` with an amount, or ``Percentage`` with a percentage.

    Start Date / End Date
        The period in which the voucher can be redeemed.

    Status
        The first that applies of: ``Inactive``; ``Not valid yet`` (before the start date); ``Expired`` (after the
        end date); ``Used up`` (the uses have reached the limit); ``Reserved`` (the uses left are reserved by
        customers right now, see below); ``Valid``.

    Uses
        How often the voucher has been redeemed in orders, and its limit (``∞`` without limit).

    Reserved
        How many customers have reserved a use of the voucher right now. When a customer enters a voucher with a
        limit in the cart, one use is reserved for this customer for 30 minutes and renewed when they order; the
        reservation ends with the order, when the customer removes the voucher, or after the 30 minutes. While all
        uses left are reserved, other customers cannot redeem the voucher; they are told that it is reserved at the
        moment. Vouchers without limit are never reserved.

.. _vouchers_management_options:

.. rst-class:: lfs-tab

Options tab
-----------

.. image:: /images/manage_voucher_group_options.png
   :alt: The Options tab of a voucher group

The format of the voucher numbers. It applies to all voucher groups, and only to vouchers created afterwards.
As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

Number prefix
    The prefix of the voucher number: PREFIX-xxxxx.

Number suffix
    The suffix of the voucher number: xxxxx-SUFFIX.

Number length
    The length of the random part of the voucher number, 10 by default. Shorter numbers are easier to guess.

Number letters
    The characters the random part is made of.

See Also
========

* :ref:`Vouchers in General <marketing_concepts_vouchers>`

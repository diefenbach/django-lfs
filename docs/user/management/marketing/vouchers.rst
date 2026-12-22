.. index:: Voucher, Voucher Group

.. _vouchers_management:

========
Vouchers
========

Vouchers are codes that customers enter in the cart to pay less, for example 10 € or 10 percent off. They are created in
voucher groups under "Marketing" > "Voucher groups", e.g. one group per campaign.

Site actions
============

Add voucher group
    Adds a voucher group.

Delete voucher group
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

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

.. _vouchers_management_vouchers:

.. rst-class:: lfs-tab

Vouchers tab
------------

.. image:: /images/manage_voucher_group_vouchers.png
   :alt: The Vouchers tab of a voucher group

Add new vouchers
    Fill in the form and click "Add vouchers":

    Quantity
        How many vouchers to create.

    Value
        The value of each voucher, an amount or a percentage depending on "Type". It has at most two decimal places.

    Start date / End date
        The period in which the vouchers can be redeemed.

    Type
        One of:

        - "Absolute": the value is an amount.
        - "Percentage": the value is a percentage.

    Effective from
        The minimum price of the products in the cart (without shipping and payment) from which the vouchers can be
        redeemed, with at most two decimal places.

    Tax
        The tax of the vouchers. Leave it empty if it is not known.

    Limit
        How often each voucher can be redeemed. ``0`` means without limit.

    Sums up
        Whether the vouchers can be combined with discounts. LFS adds up all discounts and vouchers that sum up. It
        also takes the highest one that does not sum up. The customer gets the higher of the two.

Existing vouchers
    Lists the vouchers of the group. The search finds them by number. A filter shows them by usage:

    - "All vouchers"
    - "Used vouchers"
    - "Unused vouchers"

    To delete vouchers, select them and click "Delete selected vouchers". A dialog says how many vouchers will be
    deleted and how many of them have already been used. The vouchers are deleted only after clicking "Delete
    selected vouchers" there. "Cancel" keeps them.

    The list has these columns:

    Number
        The number the customer enters in the cart.

    Type / Value
        "Absolute" with an amount, or "Percentage" with a percentage.

    Start date / End date
        The period in which the voucher can be redeemed.

    Status
        The first one that applies:

        - "Inactive"
        - "Not valid yet": before the start date
        - "Expired": after the end date
        - "Used up": the uses have reached the limit
        - "Reserved": the uses left are reserved by customers right now, see below
        - "Valid"

    Uses
        How often the voucher has been redeemed in orders, and its limit (``∞`` without limit).

    Reserved
        How many customers have reserved a use of the voucher right now. When a customer enters a voucher with a
        limit in the cart, one use is reserved for this customer for 30 minutes. The reservation is renewed when
        the customer orders. It ends with the order, when the customer removes the voucher, or after the 30
        minutes.

        While all uses left are reserved, other customers cannot redeem the voucher. They are told that it is
        reserved at the moment. Vouchers without limit are never reserved.

.. _vouchers_management_options:

.. rst-class:: lfs-tab

Options tab
-----------

.. image:: /images/manage_voucher_group_options.png
   :alt: The Options tab of a voucher group

The format of the voucher numbers. It applies to all voucher groups, and only to vouchers created afterwards.
As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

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

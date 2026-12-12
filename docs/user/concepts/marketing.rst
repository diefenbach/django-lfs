.. index:: Marketing

.. _marketing_concepts:

=========
Marketing
=========

This section describes the marketing features of LFS.

.. _marketing_concepts_accessories:

Accessories
===========

Accessories are products that are sold together with a product, like shingles with a summerhouse. They are assigned
on the :ref:`Accessories tab <products_management_accessories>` of the product. The assignment works in one
direction only: to offer the summerhouse with the shingles as well, assign it on the shingles.

Accessories are displayed on the product page, where the customer can add them to the cart together with the
product. After a product has been added to the cart, the shop offers its accessories once more.

.. _marketing_concepts_discounts:

Discounts
=========

Discounts reduce the price of the cart automatically, without the customer doing anything. A discount is
``Absolute`` (an amount) or a ``Percentage``. The shop owner can add any number of discounts in the
:ref:`Discounts management interface <discounts_management>`.

A discount is given only when it is active and the cart meets all its :ref:`criteria <criteria_concepts>`, e.g. a
minimum cart price or a country.

Without products a discount applies to the whole cart: an absolute discount takes its value off once, a percentage
discount takes its share of the price of the products in the cart.

With products (on the :ref:`Products tab <discounts_management_products>` of the discount) it applies only to them,
and only when at least one of them is in the cart: an absolute discount takes its value off each piece of these
products, but never more than the price of the cart item; a percentage discount takes its share of the price of
these cart items.

The discount is shown to the customer as an item of the cart and of the order, with its name. How several discounts
and a voucher add up is described in :ref:`marketing_concepts_sums_up`.

.. _marketing_concepts_featured_products:

Featured Products
=================

Featured products are products the shop owner wants to show prominently. They are selected and sorted
:doc:`manually </user/management/marketing/featured>` and displayed with the :ref:`featured products portlet
<portlets_concepts_featured_products>`. The start page of the default theme shows the first four active featured
products under the heading "Featured products"; without featured products it shows the top sellers under "Top
sellers".

.. _marketing_concepts_rating_mails:

Rating Mails
============

Shop owners can send :ref:`rating mails <rating_mails_management>` to ask customers to review the products they
bought. The mails go to the customers of orders that have been closed for a number of days you set (14 by default),
at most one per order; orders closed too long ago (60 days by default) get none.
See also
:ref:`reviews <reviews_concept>`.

.. _marketing_concepts_related_products:

Related Products
================

Related products are products that are somehow related to a product, e.g. the same chair in other colours. They are
assigned on the :ref:`Related products tab <products_management_related_products>` of the product, in one
direction only like accessories.

Related products are displayed with the :ref:`related products portlet <portlets_concepts_related_products>`.

.. _marketing_concepts_top_seller:

Top seller
==========

Top sellers are the best-selling products of the shop. They are displayed with the :ref:`top seller portlet
<portlets_concepts_top_seller>`:

* within a category or on a product page, the products of the category (and its subcategories) with the most
  sales, together with the top sellers chosen manually that belong to this category;
* on other pages, only the top sellers chosen manually.

The sales are counted from the orders. LFS does not update them by itself: run ``Reindex Topseller`` under
:doc:`Utils / Miscellaneous </user/management/utils/miscellaneous>` to count them again. Sales of variants count
for their product.

In the :doc:`Topseller management interface </user/management/marketing/topseller>` you add products of your own
choice to the top sellers, e.g. for a new shop without orders. A product chosen manually is placed at its position
in the list; the counted products fill the remaining places.

The shop lists the top sellers chosen manually on its own page, ``/topseller/``, in their order and with their prices,
like the products of a category; inactive products are left out. The link ``All topseller`` below the top seller
portlet leads there.

.. _marketing_concepts_vouchers:

Vouchers
========

Vouchers are another way to reduce the price for customers. A voucher is a number, e.g. ``XMAS-KJHGTRDE``, which
the shop owner hands out to customers; the customer enters it during checkout to get the reduction. Only one
voucher can be used per order.

Vouchers are created in the :ref:`Vouchers management interface <vouchers_management>`, in voucher groups, e.g.
one group per campaign; LFS generates their numbers. A voucher is ``Absolute`` (an amount) or a ``Percentage`` (of
the price of the products in the cart).

A voucher can be used only

* between its start date and its end date,
* when the price of the products in the cart reaches its minimum (``Effective from``),
* and as long as it has not been used as often as its ``Limit`` allows (0 means no limit).

Every order with the voucher counts as one use.

Reservations
------------

A voucher with a limit is reserved for the cart as soon as the customer enters it: for 30 minutes one of its uses
is held for this customer, and other customers cannot take it. If the uses that are left are all held by other
carts, the voucher is refused with the message that it is reserved at the moment; it can be used again when a
reservation expires or is released.

The reservation is renewed right before the order is placed or paid, and the order turns it into a use. It is
released when the customer removes the voucher or enters another one. This way a customer who pays with an external
payment provider keeps the voucher while paying, even if another customer enters the same number meanwhile.

.. _marketing_concepts_sums_up:

Combining discounts and vouchers
================================

Every discount and every voucher has the option ``Sums up``. LFS combines them like this:

#. It adds up all valid discounts that sum up, plus the voucher if it sums up.
#. It takes the highest discount that does not sum up, and the voucher if it does not sum up.
#. The customer gets whatever gives more: the sum of step 1, or the single highest discount or voucher of step 2.

For example, with two discounts that sum up (5 € and 3 €) and a voucher that does not (10 €), the customer gets the
voucher only (10 € instead of 8 €).

See also
========

* :ref:`Discounts Management Interface <discounts_management>`
* :ref:`Vouchers Management Interface <vouchers_management>`
* :ref:`Products Management Interface <products_management>`
* :ref:`Rating Mails Management Interface <rating_mails_management>`
* :ref:`Review Concepts <reviews_concept>`

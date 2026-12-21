.. index:: Marketing

.. _marketing_concepts:

=========
Marketing
=========

.. _marketing_concepts_accessories:

Accessories
===========

Accessories are products sold together with a product, like shingles with a
summerhouse. They are assigned on the :ref:`"Accessories" tab
<products_management_accessories>` of the product.

The assignment works in one direction only. To offer the summerhouse with the
shingles as well, assign it on the shingles.

The product page shows the accessories. There the customer can add them to the
cart together with the product. After a product has been added to the cart, the
shop offers its accessories once more.

.. _marketing_concepts_discounts:

Discounts
=========

Discounts reduce the price of the cart automatically. The customer does not have
to do anything. A discount is "Absolute" (an amount) or "Percentage". The shop
owner can add any number of discounts in the :ref:`Discounts management
interface <discounts_management>`.

A discount is given only if it is active and the cart meets all its
:ref:`criteria <criteria_concepts>`, for example a minimum cart price or a
country.

A discount without products applies to the whole cart:

* an absolute discount takes its value off once;
* a percentage discount takes its share of the price of the products in the
  cart.

A discount with products applies only to these products. They are set on the
:ref:`"Products" tab <discounts_management_products>` of the discount. The
discount applies only if at least one of them is in the cart:

* an absolute discount takes its value off each piece of these products, but
  never more than the price of the cart item;
* a percentage discount takes its share of the price of these cart items.

The customer sees the discount with its name as an item of the cart and of the
order. How several discounts and a voucher add up: see
:ref:`marketing_concepts_sums_up`.

.. _marketing_concepts_featured_products:

Featured Products
=================

Featured products are products the shop owner wants to show prominently. They
are selected and sorted :doc:`manually </user/management/marketing/featured>`.
The :ref:`featured products portlet <portlets_concepts_featured_products>`
displays them.

The start page of the default theme shows the first four active featured
products under the heading "Featured products". Without featured products, it
shows the top sellers under "Top sellers".

.. _marketing_concepts_rating_mails:

Rating Mails
============

Shop owners can send :ref:`rating mails <rating_mails_management>`. They ask
customers to review the products they bought.

* The mails go to the customers of orders that have been in one of the chosen
  order states (by default "Closed") for a set number of days (14 by default).
* Each order gets at most one mail.
* Orders that reached this state too long ago (60 days by default) get none.

See also :ref:`reviews <reviews_concept>`.

.. _marketing_concepts_related_products:

Related Products
================

Related products are products related to a product in some way, for example the
same chair in other colours. They are assigned on the :ref:`"Related products"
tab <products_management_related_products>` of the product. Like accessories,
the assignment works in one direction only.

The :ref:`related products portlet <portlets_concepts_related_products>`
displays them.

.. _marketing_concepts_top_seller:

Top seller
==========

Top sellers are the best-selling products of the shop. The :ref:`top seller
portlet <portlets_concepts_top_seller>` displays them:

* within a category or on a product page, the products of the category (and its subcategories) with the most
  sales, together with the top sellers chosen manually that belong to this category;
* on other pages, only the top sellers chosen manually.

The sales are counted from the orders. LFS does not update them by itself. To
count them again, run "Reindex topsellers" under :doc:`System / Tools
</user/management/utils/miscellaneous>`. Sales of variants count for their
product.

In the :doc:`Topseller management interface
</user/management/marketing/topseller>`, add products of your choice to the top
sellers, for example for a new shop without orders. A product chosen manually
stays at its position in the list. The counted products fill the remaining
places.

The shop lists the top sellers chosen manually on a page of their own,
``/topseller/``. They appear in their order and with their prices, like the
products of a category. Inactive products are left out. The link "All
topseller" below the top seller portlet leads there.

.. _marketing_concepts_vouchers:

Vouchers
========

Vouchers are another way to reduce the price for customers. A voucher is a
number, for example ``XMAS-KJHGTRDE``. The shop owner hands it out to customers.
The customer enters it during checkout to get the reduction. Only one voucher
can be used per order.

Vouchers are created in voucher groups in the :ref:`Vouchers management
interface <vouchers_management>`, for example one group per campaign. LFS
generates their numbers. A voucher is "Absolute" (an amount) or "Percentage"
(of the price of the products in the cart).

A voucher can be used only

* between its start date and its end date,
* when the price of the products in the cart reaches its minimum ("Effective from"),
* and as long as it has not been used as often as its "Limit" allows (0 means no limit).

Every order with the voucher counts as one use.

Reservations
------------

A voucher with a limit is reserved for the cart as soon as the customer enters
it. For 30 minutes, one of its uses is held for this customer. Other customers
cannot take it.

If other carts hold all remaining uses, the shop refuses the voucher. The
message says that the voucher is reserved at the moment. It can be used again
when a reservation expires or is released.

The reservation is renewed right before the order is placed or paid. The order
turns it into a use. The reservation is released when the customer removes the
voucher or enters another one.

So a customer who pays with an external payment provider keeps the voucher
while paying. This holds even if another customer enters the same number
meanwhile.

.. _marketing_concepts_sums_up:

Combining discounts and vouchers
================================

Every discount and every voucher has the option "Sums up". LFS combines them
like this:

#. It adds up all valid discounts that sum up, plus the voucher if it sums up.
#. It takes the highest discount that does not sum up, and the voucher if it does not sum up.
#. The customer gets whatever gives more: the sum of step 1, or the single highest discount or voucher of step 2.

An example: there are two discounts that sum up (5 € and 3 €) and a voucher that
does not (10 €). The customer gets only the voucher (10 € instead of 8 €).

See also
========

* :ref:`Discounts Management Interface <discounts_management>`
* :ref:`Vouchers Management Interface <vouchers_management>`
* :ref:`Products Management Interface <products_management>`
* :ref:`Rating Mails Management Interface <rating_mails_management>`
* :ref:`Review Concepts <reviews_concept>`

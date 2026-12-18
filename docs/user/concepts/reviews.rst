.. index:: Reviews

.. _reviews_concept:

=======
Reviews
=======

This section describes the reviews of LFS.

Overview
========

Customers can review the products of the shop.

A review consists of a score of 1 to 5 stars and any text. LFS calculates the
average rating of a product automatically. The product view and the
:ref:`average rating portlet <portlets_concepts_average_rating>` show it.

The reviews of a product with variants belong to the product itself, not to its
variants:

* the page of every variant shows all reviews of the product and its average
  rating;
* a review written on a variant's page is stored for the product;
* rating mails link to the product as well.

A logged-in customer can review a product only once. An anonymous customer can
review it once per session.

Shop administrators can control how reviews are handled, for example whether
reviews are moderated or which fields are required. See :ref:`settings
<settings_reviews>` for more.

When a review has been written, the shop sends two e-mails from its sender
address:

* A note to the shop's notification addresses. If reviews are moderated, it
  contains a link "Approve review". The link leads to the review in the
  management interface, where the review is activated. The link itself changes
  nothing.
* A thank-you to the reviewer with a link to the product. It goes out only if
  the reviewer entered an e-mail address or is logged in. In the second case it
  goes to the address of the account. If reviews are moderated, it says that the
  review appears after a check.

Shop owners can send :ref:`rating mails <rating_mails_management>` to customers.
These ask customers to rate the products they bought.

See Also
========

* :ref:`Settings <settings_reviews>`
* :ref:`Rating Mails <rating_mails_management>`

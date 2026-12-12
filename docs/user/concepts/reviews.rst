.. index:: Reviews

.. _reviews_concept:

=======
Reviews
=======

This section describes the reviews of LFS.

Overview
========

Shop customers can review the products.

A review consists of a score of 1-5 stars and an arbitrary text. The average
rating for a product is calculated automatically and displayed within the
product view and the :ref:`average rating portlet
<portlets_concepts_average_rating>`.

The reviews of a product with variants belong to the product itself, not to its variants: the page of every
variant shows all reviews of the product and its average rating, and a review written there is stored for the
product. Rating mails link to the product as well.

Logged in customers can review a product only once, anonymous customers just
once in a session.

Shop administrators can influence the way reviews are handled, e.g. whether
reviews are moderated or which fields are required. See :ref:`settings
<settings_reviews>` for more.

When a review has been written, the shop sends two e-mails: a note to the shop's notification addresses (if reviews
are moderated, with a link ``Approve review`` to the review in the management, where it is activated; the link
itself changes nothing), and a thank-you to the reviewer with a link to the product. The thank-you goes out only if the reviewer entered an e-mail
address or is logged in (then to the address of the account); if reviews are moderated, it says that the review
appears after a check. It is sent from the shop's sender address.

Shop owners can send :ref:`rating mails <rating_mails_management>` to shop
customers in order to ask them to rate the products thy bought.

See Also
========

* :ref:`Settings <settings_reviews>`
* :ref:`Rating Mails <rating_mails_management>`

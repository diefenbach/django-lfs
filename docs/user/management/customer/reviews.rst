.. index:: Review, Reviews

=======
Reviews
=======

This section describes the management interface for the product reviews of customers (``Customers / Reviews``).

List
====

.. image:: /images/manage_reviews.png
   :alt: The list of reviews

The list shows the reviews with ``ID``, ``Customer``, ``Product``, ``Rating``, ``Active`` and ``Created``, the newest
first. Click a column heading to sort by it, and a review to see the details; you delete a review on its page (see
:doc:`/user/management/lists`).

The number beside the heading counts all reviews the filter finds. More reviews load while you scroll down.

Filter
    Filter by the name of the reviewer and by ``Active`` (``All``, ``Active``, ``Inactive``). Click ``Apply`` to
    filter and ``Reset`` to show all reviews again.

Details
=======

.. image:: /images/manage_review.png
   :alt: The detail page of a review

The list on the left shows the reviews of the filter, starting with those around the open review, which is
marked. More reviews load while you scroll down; ``Load previous`` shows those before them.

The detail page of a review shows the reviewer, the product, the rating and the comment.

Publish or hide a review
    Select ``Active`` ``Yes`` or ``No`` and click ``Update``. Only active reviews are displayed in the shop. Whether
    new reviews must be activated first depends on the setting ``REVIEWS_IS_MODERATED``; in that case the reviewer
    was told by e-mail that the review appears after a check (see :ref:`reviews_concept`). The mail about a new
    review to the shop's notification addresses links this page (``Approve review``).

Delete Review
    Deletes the review, after a confirmation.

All Reviews
    Back to the list.

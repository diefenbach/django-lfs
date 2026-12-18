.. index:: Review, Reviews

=======
Reviews
=======

This section describes the page "Sales" > "Reviews". It manages the product reviews of customers.

List
====

.. image:: /images/manage_reviews.png
   :alt: The list of reviews

The list shows the reviews with "ID", "Customer", "Product", "Rating", "Active" and "Created", the newest first.
Click a column heading to sort by it. Click a review to see the details. A review is deleted on its page (see
:doc:`/user/management/lists`).

The number beside the heading counts all reviews the filter finds. More reviews load on scrolling down.

Filter
    Filter by the name of the reviewer and by "Active" ("All", "Active", "Inactive"). Click "Apply" to filter and
    "Reset" to show all reviews again.

Details
=======

.. image:: /images/manage_review.png
   :alt: The detail page of a review

The list on the left shows the reviews of the filter, starting with those around the open review, which is marked.
More reviews load on scrolling down. "Load previous" shows the reviews before them.

The detail page of a review shows the reviewer, the product, the rating and the comment.

Publish or hide a review
    Select "Active" "Yes" or "No" and click "Update". Only active reviews are displayed in the shop.

    Whether new reviews must be activated first depends on the setting ``REVIEWS_IS_MODERATED``. In that case the
    reviewer was told by e-mail that the review appears after a check (see :ref:`reviews_concept`). The shop's
    notification addresses get a mail about each new review. It links to this page ("Approve review").

Delete review
    Deletes the review, after a confirmation.

Reviews
    "Reviews" in the heading leads back to the list.

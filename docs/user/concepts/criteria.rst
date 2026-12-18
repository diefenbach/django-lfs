.. index:: Criteria

.. _criteria_concepts:

========
Criteria
========

This section describes the concepts of criteria.

Overview
========

Criteria are a central concept of LFS. Several places use them to restrict or
display information based on the current situation. Examples are the products
in the cart or the country the products are delivered to.

A criterion has a value and an operator. Both decide whether the criterion is
true or false. The section "Criteria" below describes this in more detail.

Criteria are used within:

* Payment methods

* Payment method's prices

* Shipping methods

* Shipping method's prices

* Discounts

For example, a shipping method is only available if all of its criteria are
true.

Criteria
========

This section describes the types of criteria and their operators.

Cart Price
----------

Description
^^^^^^^^^^^

Tests the gross price of all products in the cart. Costs for shipping, payment
and so on do not count.

Value
^^^^^

A number. LFS compares it with the gross price of all products in the cart.

Operators
^^^^^^^^^

Equal to
    The criterion is true if the gross cart price equals the entered value.

Less than
    The criterion is true if the gross cart price is less than the entered value.

Less than or equal to
    The criterion is true if the gross cart price is less than or equal to the entered value.

Greater than
    The criterion is true if the gross cart price is greater than the entered value.

Greater than or equal to
    The criterion is true if the gross cart price is greater than or equal to the entered value.

Payment Method
--------------

Description
^^^^^^^^^^^

Provides tests for the payment methods of the shop.

Value
^^^^^

Any selection of the shop's payment methods.

Operators
^^^^^^^^^

Is selected
    The criterion is true if the currently selected payment method is among
    the selected payment methods.

Is not selected
    The criterion is true if the currently selected payment method is not among
    the selected payment methods.

Is valid
    The criterion is true if all of the selected payment methods are valid.

Is not valid
    The criterion is true if none of the selected payment methods is valid.

Shipping Method
---------------

Description
^^^^^^^^^^^

Provides tests for the shipping methods of the shop.

Value
^^^^^

Any selection of the shop's shipping methods.

Operators
^^^^^^^^^

Is selected
    The criterion is true if the currently selected shipping method is among
    the selected shipping methods.

Is not selected
    The criterion is true if the currently selected shipping method is not among
    the selected shipping methods.

Is valid
    The criterion is true if all of the selected shipping methods are valid.

Is not valid
    The criterion is true if none of the selected shipping methods is valid.

Country
-------

Description
^^^^^^^^^^^

Tests the country of the customer's shipping address.

Value
^^^^^

Any selection of the shop's shipping countries.

Operators
^^^^^^^^^

Is selected
    The criterion is true if the customer's shipping country is among the
    selected countries.

Is not selected
    The criterion is true if the customer's shipping country is not among the
    selected countries.

Combined Length And Girth
-------------------------

Description
^^^^^^^^^^^

Tests the total combined length and girth (clag) of all products in the cart.
LFS calculates the clag as follows::

    (2 * maximum width) + (2 * total height) + maximal length

Value
^^^^^

A number. LFS compares it with the total clag of all products in the cart.

Operators
^^^^^^^^^

Equal to
    The criterion is true if the total clag equals the entered value.

Less than
    The criterion is true if the total clag is less than the entered value.

Less than or equal to
    The criterion is true if the total clag is less than or equal to the entered value.

Greater than
    The criterion is true if the total clag is greater than the entered value.

Greater than or equal to
    The criterion is true if the total clag is greater than or equal to the entered value.

Height
------

Description
^^^^^^^^^^^

Tests the total height of all products in the cart.

Value
^^^^^

A number. LFS compares it with the total height of all products in the cart.

Operators
^^^^^^^^^

Equal to
    The criterion is true if the total height of all products in the cart equals the entered value.

Less than
    The criterion is true if the total height of all products in the cart is less than the entered value.

Less than or equal to
    The criterion is true if the total height of all products in the cart is less than or equal to the entered value.

Greater than
    The criterion is true if the total height of all products in the cart is greater than the entered value.

Greater than or equal to
    The criterion is true if the total height of all products in the cart is greater than or equal to the entered value.

Length
------

Description
^^^^^^^^^^^

Tests the maximum length of all products in the cart.

Value
^^^^^

A number. LFS compares it with the maximum length of all products in the cart.

Operators
^^^^^^^^^

Equal to
    The criterion is true if the maximum length of all products in the cart equals the entered value.

Less than
    The criterion is true if the maximum length of all products in the cart is less than the entered value.

Less than or equal to
    The criterion is true if the maximum length of all products in the cart is less than or equal to the entered value.

Greater than
    The criterion is true if the maximum length of all products in the cart is greater than the entered value.

Greater than or equal to
    The criterion is true if the maximum length of all products in the cart is greater than or equal to the entered value.

Weight
------

Description
^^^^^^^^^^^

Tests the total weight of all products in the cart.

Value
^^^^^

A number. LFS compares it with the total weight of all products in the cart.

Operators
^^^^^^^^^

Equal to
    The criterion is true if the total weight of all products in the cart equals the entered value.

Less than
    The criterion is true if the total weight of all products in the cart is less than the entered value.

Less than or equal to
    The criterion is true if the total weight of all products in the cart is less than or equal to the entered value.

Greater than
    The criterion is true if the total weight of all products in the cart is greater than the entered value.

Greater than or equal to
    The criterion is true if the total weight of all products in the cart is greater than or equal to the entered value.

Width
-----

Description
^^^^^^^^^^^

Tests the maximum width of all products in the cart.

Value
^^^^^

A number. LFS compares it with the maximum width of all products in the cart.

Operators
^^^^^^^^^

Equal to
    The criterion is true if the maximum width of all products in the cart equals the entered value.

Less than
    The criterion is true if the maximum width of all products in the cart is less than the entered value.

Less than or equal to
    The criterion is true if the maximum width of all products in the cart is less than or equal to the entered value.

Greater than
    The criterion is true if the maximum width of all products in the cart is greater than the entered value.

Greater than or equal to
    The criterion is true if the maximum width of all products in the cart is greater than or equal to the entered value.

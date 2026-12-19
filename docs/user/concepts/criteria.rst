.. index:: Criteria

.. _criteria_concepts:

========
Criteria
========

Overview
========

Criteria are conditions that decide what the shop offers in the current
situation. For example, they check:

* the products in the cart
* the country the products are delivered to

A criterion has a value and an operator. Both decide whether the criterion is
true or false. Details follow under "Criteria" below.

Criteria are used within:

* Payment methods

* Payment method's prices

* Shipping methods

* Shipping method's prices

* Discounts

* Customer taxes

For example, a shipping method is only available if all of its criteria are
true.

Where a product is checked on its own, for example for the delivery time on the
product page, the criteria test this product instead of the cart.

Criteria
========

LFS has the following types of criteria.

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

Any selection of the shop's active payment methods.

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

Any selection of the shop's active shipping methods.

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

The total height adds the height of each cart item once, regardless of its
quantity.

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

Tests the total height of all products in the cart, multiplied by their
quantity.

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

Tests the total weight of all products in the cart, multiplied by their
quantity.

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

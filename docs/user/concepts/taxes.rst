.. index:: Taxes

.. _taxes_concept:

=====
Taxes
=====

.. Note::

      If taxes do not differ between customers, nothing here needs attention.

Overview
========

Taxes decide the gross price customers pay, for example 19 % VAT. There are two
types of taxes:

* product taxes
* customer taxes

**Product taxes** define the default tax of a product. LFS uses them to
calculate the default net or gross price of a product. Which of the two depends
on the type of price entered for the product. Product taxes are assigned
directly to the product.

**Customer taxes** define the tax for a specific customer, for example for the
country the goods are delivered to. They are managed centrally. LFS takes the
first customer tax whose criteria are met.

Calculating Taxes
=================

The following examples explain how LFS calculates taxes.

Example 1
---------

The entered price of a product includes tax. It is the gross price of the
product. In other words, the product's "Price calculator" is "Price includes
tax".

LFS calculates the net price of the product from the product tax assigned to
the product.

LFS then calculates the product's gross price for a customer. For this it uses
the first customer tax whose criteria are met, typically a "Country" criterion
with the country of the shipping address. If there is no customer tax for the
customer, LFS falls back to the product tax.

Example 2
---------

The entered price of a product excludes tax. It is the net price of the
product. In other words, the product's "Price calculator" is "Price excludes
tax".

LFS takes the entered price as it is. It calculates the product's gross price
from the first customer tax whose criteria are met, typically a "Country"
criterion with the country of the shipping address. If there is no customer tax
for the customer, LFS falls back to the product tax.

Rounding to cents
=================

LFS rounds every amount that customers see on its own to whole cents, half up. These amounts are the price of one
unit, each line of the cart, shipping, payment, each discount and the voucher. The total and the included tax are the
sums of these rounded amounts. So they always add up on the cart, in the checkout, on the order and in the order
mails. The order stores exactly the amounts the customer saw.

* With "Price includes tax", LFS rounds the gross price of the unit, multiplies it by the quantity and rounds the
  line again. The tax of a line is its share of the rounded line price. The net price is the rest.
* With "Price excludes tax", LFS rounds the net price of the unit, multiplies it by the quantity and rounds the line
  again. It calculates the tax of the line from the rounded net price and rounds it. The gross price is net plus tax.

For example, 10 units of a product with the net price 0.05 and 19 % tax cost 0.50 net plus 0.10 tax, 0.60 in total.

Conclusion
==========

Both examples show: LFS uses the product tax when it finds no customer tax. So
if taxes do not need to differ between customers, customer taxes can be ignored
entirely. Simply assign the default taxes directly to the products.

See Also
========

* :ref:`Manage product taxes <product_taxes_management>`
* :ref:`Manage customer taxes <management-customer-taxes>`

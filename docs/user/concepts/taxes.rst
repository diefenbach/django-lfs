.. index:: Taxes

.. _taxes_concept:

=====
Taxes
=====

This section describes how LFS calculates taxes.

.. Note::

      If taxes do not differ between customers, the rest of this section can
      safely be ignored.

Overview
========

There are two types of taxes: product taxes and customer taxes.

**Product taxes** define the default tax of a product. LFS uses them to
calculate the default net or gross price of a product. Which of the two depends
on the type of price entered for the product. Product taxes are assigned
directly to the product.

**Customer taxes** define the tax for a specific customer, that is, for the
country the goods are delivered to. They are managed centrally. LFS selects
them automatically for the calculation.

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
the customer tax entered for the country of the customer's shipping address. If
there is no customer tax for the customer, LFS falls back to the product tax.

Example 2
---------

The entered price of a product excludes tax. It is the net price of the
product. In other words, the product's "Price calculator" is "Price excludes
tax".

LFS takes the entered price as it is. It calculates the product's gross price
from the customer tax entered for the country of the customer's shipping
address. If there is no customer tax for the customer, LFS falls back to the
product tax.

Conclusion
==========

Both examples show: LFS uses the product tax when it finds no customer tax. So
if taxes do not need to differ between customers, customer taxes can be ignored
entirely. Simply assign the default taxes directly to the products.

See Also
========

* :ref:`Manage product taxes <product_taxes_management>`
* :ref:`Manage customer taxes <management-customer-taxes>`

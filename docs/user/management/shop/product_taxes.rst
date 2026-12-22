.. index:: single: Tax; Product

.. _product_taxes_management:

=============
Product Taxes
=============

Product taxes are the tax rates the shop charges, for example 19 % for most goods. Each product, shipping method and
payment method gets one of them. They are added and changed under "Shop" > "Product taxes".

On the left are all product taxes with their rate and description, lowest rate first. On the right is the selected
tax.

Site Actions
============

Add product tax
    Opens a dialog to add a product tax with its "Rate" and "Description".

Delete product tax
    Deletes the selected product tax, after a confirmation.

    .. warning::

        The tax is removed from everything that uses it:

        * products
        * shipping methods
        * payment methods
        * discounts
        * vouchers

        They have no tax afterwards. Assign another tax to them before deleting it.

View in shop
    Opens the shop in a new tab.

.. rst-class:: lfs-tab

Data tab
========

.. image:: /images/manage_product_tax_data.png
   :alt: The Data tab of a product tax

Rate
    The tax rate in percent, e.g. ``19``.

Description
    A short description for internal use only.

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

See also
========

* :ref:`General about taxes <taxes_concept>`
* :ref:`Manage Customer Taxes <management-customer-taxes>`

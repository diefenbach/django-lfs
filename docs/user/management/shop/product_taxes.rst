.. index:: single: Tax; Product

.. _product_taxes_management:

=============
Product Taxes
=============

This section describes the management interface for product taxes (``Shop / Product Taxes``): the tax rates you
select for products, shipping and payment methods.

On the left are all product taxes with their rate and description, lowest rate first; on the right the selected
tax.

Site Actions
============

Add Tax
    Opens a dialog to add a product tax with its ``Rate`` and ``Description``.

Delete Tax
    Deletes the selected product tax, after a confirmation.

    .. warning::

        The tax is removed from all products, shipping methods, payment methods, discounts and vouchers that use
        it; they have no tax afterwards. Assign another tax to them before you delete it.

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

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

See also
========

* :ref:`General about taxes <taxes_concept>`
* :ref:`Manage Customer Taxes <management-customer-taxes>`

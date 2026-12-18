.. _getting_started:

===============
Getting Started
===============

This page describes the first steps after the installation (see :doc:`/introduction/installation`). It leads from an
empty shop to a first product that customers can buy.

``lfs_init`` has already created the shop with:

* a delivery time,
* the shipping method "Standard",
* the payment methods "Direct debit", "Cash on delivery" and "Prepayment",
* the pages "Terms and Conditions" and "Imprint",
* the country "USA".

Log In
======

#. Open http://127.0.0.1:8000/manage/dashboard/.

#. Log in with the user created with ``createsuperuser``.

The menu at the top leads to all areas of the management interface: "Catalog", "Sales", "Marketing", "Content",
"Shop" and "System".

Adding and deleting happen in dialogs. Their buttons are always in the same order. "Cancel" on the left closes the
dialog without changes. The button on the right names what it does, such as "Add shipping method" or "Delete shipping
method". Before something is deleted, the dialog shows what it is and what happens to the data that depends on it. It
also points out that a deletion cannot be undone.

Add Countries
=============

The shop offers only the countries that exist in the database. ``lfs_init`` creates "USA". Add the countries the shop
sells to in Django's admin:

#. Open http://127.0.0.1:8000/admin/ and go to "Core / Countries".

#. Click "Add country". Enter the "Country code" (ISO 3166, for instance ``DE``) and the "Name", and save.

Enter Shop Settings
===================

#. Go to "Shop / Shop settings". The "Data" tab opens.

#. Enter the "Name" of the shop, for instance ``ACME Inc``. The shop uses it in several places, for example in the
   meta title of all HTML pages.

#. Enter the full name of the shop owner under "Shop owner".

#. Enter the "Sender email". All e-mails of the shop come from this address, for example the order confirmation for
   the customer.

#. Enter the "Notification emails". All notifications go to these addresses, for example when an order has been
   submitted.

#. Click "Save".

#. Go to the "Default values" tab.

#. Select the "Price calculator". It applies to all products that do not have their own.

#. Select the "Invoice countries" and "Shipping countries". Customers choose from these during checkout.

#. Select the "Default shipping country". It is preselected during checkout.

#. Click "Save".

Add Product Taxes
=================

#. Go to "Shop / Product taxes" and click "Add product tax".

#. Enter the "Rate" in percent, for instance 19.0.

#. Click "Add product tax".

Check the Delivery Time
=======================

#. Go to "Shop / Delivery times". ``lfs_init`` has created a delivery time of 1 to 2 days.

#. If delivery takes longer, change "Min", "Max" and "Unit". Click "Save".

Add Categories
==============

#. Go to "Catalog / Categories" and click "Add top category".

#. Enter a "Name" and a "Slug". The slug is the category's part of the URL, for instance ``chairs``.

#. Click "Add category". The "Data" tab of the new category opens.

#. Enter a "Description". The category's page shows it.

#. Click "Save".

#. Go to the "View" tab.

#. Select "Category with products" as "Category template". This template shows the products of the category.

#. Click "Save".

Add Products
============

#. Go to "Catalog / Products" and click "Add product".

#. Enter a "Name" and a "Slug" and click "Add product". The "Data" tab of the new product opens.

#. Enter the "SKU" of the product. This is its unique ID, for instance from the ERP system.

#. Enter the "Price" and select the "Tax".

#. Enter a "Short description". Overviews show it, for example a category's list of products.

#. Enter a "Description". The product's page shows it.

#. Check "Active". Customers see only active products.

#. Click "Save".

#. Go to the "Categories" tab, select the category from above and click "Save".

#. Go to the "Images" tab, choose the images of the product and click "Upload images".

#. Click "View in shop". The product opens in the shop in a new tab.

Set the Currency
================

The currency is a project setting. The default is ``EUR``::

    LFS_CURRENCY = "USD"

What's Next?
============

* Add more categories and products.

* :ref:`Add accessories to products <products_management_accessories>`.

* :ref:`Add related products to products <products_management_related_products>`.

* :doc:`Add variants </user/howtos/how_to_variants>`.

* :doc:`Manage taxes </user/management/shop/product_taxes>`.

* :doc:`Manage shipping methods </user/howtos/how_to_shipping_method>`.

* :doc:`Manage payment methods </user/howtos/how_to_payment_method>`.

* :doc:`Manage delivery times </user/management/shop/delivery_times>`.

* :ref:`Manage stock information <products_management_stock>`.

* Before the shop goes live, edit the pages "Terms and Conditions" and "Imprint" under "Content / Pages".

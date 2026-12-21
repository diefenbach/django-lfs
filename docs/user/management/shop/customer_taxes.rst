.. index:: Customer Tax
    single: Tax; Customer

.. _management-customer-taxes:

==============
Customer Taxes
==============

A customer tax replaces the product tax for certain customers, for example for customers from another country. It
applies when its criteria are met. Customer taxes are added and changed under "Shop" > "Customer taxes".

On the left are all customer taxes with their rate, lowest rate first. On the right is the selected customer tax
with its tabs.

Site Actions
============

Add customer tax
    Opens a dialog to add a customer tax with its "Rate" and "Description".

Delete customer tax
    Deletes the selected customer tax, after a confirmation. Its criteria are deleted as well.

.. _customer_taxes_management_tabs:

Tabs
====

A customer tax has these tabs, from left to right:

* :ref:`Data <customer_taxes_management_data>`
* :ref:`Criteria <customer_taxes_management_criteria>`

.. _customer_taxes_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_customer_tax_data.png
   :alt: The Data tab of a customer tax

Rate
    The tax rate in percent.

Description
    A short description for internal use only.

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

.. _customer_taxes_management_criteria:

.. rst-class:: lfs-tab

Criteria tab
------------

.. image:: /images/manage_customer_tax_criteria.png
   :alt: The Criteria tab of a customer tax with a country criterion

The customer tax applies when all its criteria are met, e.g. a "Country" criterion for the countries it is valid
for. To add a criterion:

#. Click "Add criterion".
#. Select the type, operator and value of the criterion.
#. Click "Save" at the bottom of the screen.

Values with several choices, such as countries, are ticked as checkboxes. Above a list of more than eight values, a
search field filters it.

Drag a row by its handle to change the order of the criteria. With the keyboard, focus the handle and press
``Alt`` and the up or down arrow.

The trash can marks a criterion "Will be deleted". Click it again to keep the criterion. Nothing changes before
"Save". "Cancel" discards all changes.

See also
========

* :ref:`Taxes in general <taxes_concept>`
* :ref:`Criteria in general <criteria_concepts>`
* :ref:`Manage product taxes <product_taxes_management>`

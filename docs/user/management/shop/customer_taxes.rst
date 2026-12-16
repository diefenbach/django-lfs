.. index:: Customer Tax
    single: Tax; Customer

.. _management-customer-taxes:

==============
Customer Taxes
==============

This section describes the management interface for customer taxes (``Shop / Customer taxes``): tax rates that
apply instead of the product tax when their criteria are met, for instance for customers from another country.

On the left are all customer taxes with their rate, lowest rate first; on the right the selected customer tax with
its tabs.

Site Actions
============

Add Customer Tax
    Opens a dialog to add a customer tax with its ``Rate`` and ``Description``.

Delete Customer Tax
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

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _customer_taxes_management_criteria:

.. rst-class:: lfs-tab

Criteria tab
------------

.. image:: /images/manage_customer_tax_criteria.png
   :alt: The Criteria tab of a customer tax with a country criterion

The customer tax applies when all its criteria are met, e.g. a ``Country`` criterion for the countries it is valid for.
Click ``Add criterion``, select the type, operator and value of each criterion, and click ``Save`` at the bottom of the
screen. Values with several choices, such as countries, are ticked as checkboxes; above a list of more than eight
values, a search field filters it. Drag a row by its handle to change the order of the criteria; with the keyboard,
focus the handle and press ``Alt`` and the up or down arrow. The trash can marks a criterion ``Will be deleted`` (click
it again to keep it). Nothing changes before ``Save``; ``Cancel`` discards all changes.

See also
========

* :ref:`Taxes in general <taxes_concept>`
* :ref:`Criteria in general <criteria_concepts>`
* :ref:`Manage product taxes <product_taxes_management>`

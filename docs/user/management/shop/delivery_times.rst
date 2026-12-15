.. index:: Delivery time

.. _delivery_times_management:

==============
Delivery times
==============

This section describes the management interface for delivery times (``Shop / Delivery Times``).

On the left are all delivery times, shortest first; the search finds them by min, max, unit and description. On
the right is the selected delivery time.

Site Actions
============

Add Delivery Time
    Opens a dialog to add a delivery time with its ``Min``, ``Max`` and ``Unit``.

Delete Delivery Time
    Deletes the selected delivery time, after a confirmation. Products, shipping methods and the shop's default
    delivery time (see :doc:`preferences`) that use it are left without a delivery time.

View in shop
    Opens the shop in a new tab.

.. rst-class:: lfs-tab

Data tab
========

.. image:: /images/manage_delivery_time_data.png
   :alt: The Data tab of a delivery time

Min
    The minimal delivery time.

Max
    The maximal delivery time.

Unit
    The unit of the delivery time: ``hours``, ``days``, ``weeks`` or ``months``.

Description
    A short description for internal use only.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

See also
========

* :ref:`General about delivery times <delivery_times_concepts>`
* :doc:`shipping_methods`
* :ref:`Product stock data <products_management_stock>`

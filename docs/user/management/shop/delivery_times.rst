.. index:: Delivery time

.. _delivery_times_management:

==============
Delivery times
==============

Delivery times tell customers how long it takes until an order arrives, for example 1 to 3 days. They are added and
changed under "Shop" > "Delivery times".

On the left are all delivery times, ordered by their minimum value ("Min"). The search finds them by min, max, unit
and description. On the right is the selected delivery time.

Site Actions
============

Add delivery time
    Opens a dialog to add a delivery time with its "Min", "Max" and "Unit".

Delete delivery time
    Deletes the selected delivery time, after a confirmation. Products and shipping methods that use it are left
    without a delivery time. The same applies to the shop's default delivery time (see :doc:`preferences`).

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
    The unit of the delivery time, one of:

    * "hours"
    * "days"
    * "weeks"
    * "months"

Description
    A short description for internal use only.

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

See also
========

* :ref:`General about delivery times <delivery_times_concepts>`
* :doc:`shipping_methods`
* :ref:`Product stock data <products_management_stock>`

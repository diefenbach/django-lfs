.. index:: Manufacturer

.. _manufacturers_management:

=============
Manufacturers
=============

This section describes the management interface for manufacturers (``Shop / Manufacturers``).

On the left are all manufacturers (searchable by name), on the right the selected manufacturer with its tabs.

Site Actions
============

Add Manufacturer
    Opens a dialog to add a manufacturer with its ``Name`` and ``Slug``.

Delete Manufacturer
    Deletes the selected manufacturer, after a confirmation. Its products stay; they just have no manufacturer
    any more.

View Manufacturer
    Opens the manufacturer's page in the shop.

.. _manufacturers_management_tabs:

Tabs
====

A manufacturer has these tabs, from left to right:

* :ref:`Data <manufacturers_management_data>`
* :ref:`Products <manufacturers_management_products>`
* :ref:`SEO <manufacturers_management_seo>`
* :ref:`Portlets <manufacturers_management_portlets>`

.. _manufacturers_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_manufacturer_data.png
   :alt: The Data tab of a manufacturer

Name
    The name of the manufacturer.

Slug
    The unique last part of the manufacturer's URL.

Short description
    A short description, displayed in the list of all manufacturers.

Description
    The detailed description, displayed on the manufacturer's page.

Image
    The logo of the manufacturer. Drop an image file on the upload area or click it to choose one; it is stored with
    ``Save``. Check ``Delete image`` beside the ``Current Image`` to remove it.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _manufacturers_management_products:

.. rst-class:: lfs-tab

Products tab
------------

.. image:: /images/manage_manufacturer_products.png
   :alt: The Products tab of a manufacturer

This tab assigns products to the manufacturer; the ``Manufacturer`` field on the :ref:`Data tab of a product
<products_management_data>` does the same.

Add products
    In the section ``Products`` (searchable by name, filtered by category) select the products and click
    ``Add to Manufacturer``.

Remove products
    In the section ``Assigned Products`` select the products and click ``Remove from Manufacturer``.

.. _manufacturers_management_seo:

.. rst-class:: lfs-tab

SEO tab
-------

.. image:: /images/manage_manufacturer_seo.png
   :alt: The SEO tab of a manufacturer

This tab is used to optimize the manufacturer's page for search engines. As soon as you change a field, ``Save`` and
``Cancel`` appear at the bottom of the screen: ``Save`` saves the changes, ``Cancel`` discards them.

Meta title
    Displayed in the title tag of the manufacturer's page. The default is ``<name>``, the name of the manufacturer.

Meta description
    Displayed in the meta description tag of the manufacturer's page.

Meta keywords
    Displayed in the meta keywords tag of the manufacturer's page.

.. note::

    You can use these placeholders in the fields:

    <name>
        The name of the manufacturer.

    <short-description>
        The short description of the manufacturer (only in meta keywords and meta description).

.. _manufacturers_management_portlets:

.. rst-class:: lfs-tab

Portlets tab
------------

.. image:: /images/manage_manufacturer_portlets.png
   :alt: The Portlets tab of a manufacturer

This tab is used to assign :term:`portlets` to the manufacturer's page. Unlike categories, products and pages it
has no ``Blocked parent slots``.

To add, edit, delete and sort portlets see :ref:`Managing portlets <portlets_concepts_manage>`.

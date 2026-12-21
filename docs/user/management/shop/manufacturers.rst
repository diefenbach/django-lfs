.. index:: Manufacturer

.. _manufacturers_management:

=============
Manufacturers
=============

Manufacturers are the companies that make the products, for example a furniture maker. A product can have one
manufacturer. The shop shows a page for each manufacturer. Manufacturers are added and changed under "Catalog" >
"Manufacturers".

On the left are all manufacturers, searchable by name. On the right is the selected manufacturer with its tabs.

Site Actions
============

Add manufacturer
    Opens a dialog to add a manufacturer with its "Name" and "Slug". The slug is filled in from the name while
    typing. Once the slug has been changed by hand, it stays as written.

Delete manufacturer
    Deletes the selected manufacturer, after a confirmation. Its products stay; they just have no manufacturer any
    more.

View in shop
    Opens the manufacturer's page in the shop, in a new tab.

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
    The logo of the manufacturer. Drop an image file on the upload area, or click the area to choose a file. The
    image is stored with "Save". The "Current image" stands above the upload area. Check "Delete image" below it to
    remove it.

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

.. _manufacturers_management_products:

.. rst-class:: lfs-tab

Products tab
------------

.. image:: /images/manage_manufacturer_products.png
   :alt: The Products tab of a manufacturer: the products on the left, the products of the manufacturer on the right

This tab assigns the manufacturer to products and removes it from them. On the left are the products, on the right
the products of the manufacturer. The "Manufacturer" field on the :ref:`Data tab of a product
<products_management_data>` does the same for one product. A product has at most one manufacturer.

Select products
    Click a row to select it. Ctrl+click (Cmd+click on a Mac) adds a row to the selection or removes it.
    Shift+click selects all rows from the row clicked last to this one. A double click on a row opens the product.

Add products
    The section "Products" on the left offers the products:

    - The search finds them by name or SKU.
    - A category filter limits them to one category. The categories can be searched by name.
    - "Only active products" limits them to active products. It is on at first.
    - More products load on scrolling down.

    Select products there and drag them into the products of the manufacturer on the right, which are marked as
    the place to drop them. They go to the top, marked "New".

    A product that has another manufacturer shows it below its name. Saving moves it to this manufacturer. Before
    such a product is saved, a dialog lists the products that change their manufacturer, each with its current
    one. "Save and move" moves them. "Cancel" goes back to the page, and the changes stay unsaved.

    Variants are not offered, because the shop shows a variant with the manufacturer of its product.

Remove products
    Select products in "Products of this manufacturer" and drag them to the products on the left. They go to the top
    of the products, marked "Will be removed". Saving leaves them without a manufacturer.

Products of this manufacturer
    The list is sorted by name. More products load on scrolling down. The search above the list finds them by name or
    SKU.

Save
    Changes take effect only with "Save", which appears at the bottom as soon as something has changed. "Cancel"
    brings back the stored products. Searching and scrolling either list keeps unsaved changes. Saving changes only
    the moved products, also when not all products of the manufacturer have been loaded.

.. _manufacturers_management_seo:

.. rst-class:: lfs-tab

SEO tab
-------

.. image:: /images/manage_manufacturer_seo.png
   :alt: The SEO tab of a manufacturer

This tab optimizes the manufacturer's page for search engines. As soon as a field changes, "Save" and "Cancel"
appear at the bottom of the screen. "Save" saves the changes, "Cancel" discards them.

Meta title
    Displayed in the title tag of the manufacturer's page, up to 100 characters. The default is ``<name>``, the name
    of the manufacturer. The field is optional. When it is empty, the shop shows the name of the manufacturer.

Meta description
    Displayed in the meta description tag of the manufacturer's page.

Meta keywords
    Displayed in the meta keywords tag of the manufacturer's page.

.. note::

    These placeholders can be used in the fields:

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

This tab assigns :term:`portlets` to the manufacturer's page. Unlike categories, products and pages, it has no
"Blocked parent slots".

To add, edit, delete and sort portlets, see :ref:`Managing portlets <portlets_concepts_manage>`.

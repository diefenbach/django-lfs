.. index:: Category

.. _categories_management:

==========
Categories
==========

This section describes the category management interface (``Catalog / Categories``).

On the left is the tree of all categories, on the right the selected category with its tabs.

Site Actions
============

Add Top Category
    Adds a category to the root of the catalog. The dialog asks for the ``Name`` and the ``Slug`` (the unique last
    part of the URL) of the new category; ``Add category`` adds it and opens it. The slug is filled from the name
    while you type it; once you change the slug yourself, it stays as you wrote it.

Add Category
    Adds a sub category to the selected category, with the same dialog.

Delete Category
    Deletes the selected category, after a confirmation. If the category has sub categories, the dialog asks what
    should happen to them:

    ``Move subcategories up one level``
        The default. The sub categories, with their own sub categories, take the place of the deleted category in
        the tree: under its parent category, or at the top level if the deleted category was a top-level category.

    ``Delete subcategories as well``
        Deletes the category together with all its sub categories, nested ones included. The dialog shows how many
        that are.

    Products are never deleted: they stay in the shop and are only removed from the deleted categories.

View in shop
    Opens the category in the shop, in a new tab.

Category Tree
=============

Search
    Filters the tree by the name of the category.

Expand all / Collapse all
    The buttons beside the heading open or close all branches of the tree.

Move categories
    Click the lock button beside the heading to switch on drag and drop, then drag a category by its handle to its
    new place, also into another category. Click the button again to lock the tree.

.. _categories_management_tabs:

Tabs
====

A category has these tabs, from left to right:

* :ref:`Data <categories_management_data>`
* :ref:`View <categories_management_view>`
* :ref:`Products <categories_management_products>`
* :ref:`SEO <categories_management_seo>`
* :ref:`Portlets <categories_management_portlets>`

.. _categories_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_category_data.png
   :alt: The Data tab of a category, with the category tree on the left

Name
    The name of the category. It is displayed in several places, e.g. in category overviews and on top of the
    category page.

Slug
    The unique last part of the category's URL.

Short description
    A short description of the category, used in overviews.

Description
    The detailed description of the category, displayed on the category page. The number of products stands beside
    it, level with its last line; without a description it stands beside the category's name.

Exclude from navigation
    If checked, the category is not displayed in the navigation of the shop.

Image
    The image of the category, displayed in category overviews and on the category page. Drop an image file on the
    upload area or click it to choose one; it is stored with ``Save``. The ``Current image`` stands above the upload
    area; check ``Delete image`` below it to remove it.

Static block Above / Static block Below
    An optional :ref:`static block <static_blocks_concepts>`, displayed above resp. below the products or sub
    categories on the category page.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _categories_management_view:

.. rst-class:: lfs-tab

View tab
--------

.. image:: /images/manage_category_view.png
   :alt: The View tab of a category

Category template
    Decides whether the category page displays the products of the category (``Category with products``) or its sub
    categories (``Category with subcategories``). A theme can provide more templates.

Show all products
    If checked, the category page displays also the products of all sub categories; otherwise only the products
    assigned directly to the category.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _categories_management_products:

.. rst-class:: lfs-tab

Products tab
------------

.. image:: /images/manage_category_products.png
   :alt: The Products tab of a category: the products on the left, the products of the category on the right

This tab puts products into the category and takes them out: the products on the left, the products of the category
on the right.

Select products
    Click a row to select it. Ctrl+click (Cmd+click on a Mac) adds a row to the selection or removes it from it;
    Shift+click selects all rows from the row clicked last to this one. A double click on a row opens the product.

Add products
    In the section ``Products`` (searchable by name or SKU, filtered by a category, which can be searched by name, and,
    with ``Only active products``, which is on at first, limited to active products; more products load as you scroll
    down) select the products and drag them into the products of the category on the right, which are marked as the
    place to drop them. They go to the top, marked ``New``. Variants can be put into a category too; they follow their
    product, indented under it, and show their options, e.g. ``Colour: Red``.

Remove products
    Select products in ``Products of this category`` and drag them to the products on the left. They go to the top of
    the products, marked ``Will be removed``.

Products of this category
    The list is sorted by name; the shop sorts the products itself (the customer chooses the sorting). More products
    load as you scroll down, and the search above the list finds them by name or SKU.

Save
    Changes take effect only with ``Save``, which appears at the bottom as soon as something has changed; ``Cancel``
    brings back the stored products. Searching and scrolling either list keeps unsaved changes. Saving changes only
    the products you moved, also when not all products of the category have been loaded.

.. _categories_management_seo:

.. rst-class:: lfs-tab

SEO tab
-------

.. image:: /images/manage_category_seo.png
   :alt: The SEO tab of a category

This tab is used to optimize the category page for search engines.

Meta title
    Displayed in the title tag of the category page, up to 100 characters. The default is ``<name>``, the name of
    the category. Optional: when it is empty, the shop shows the name of the category.

Meta description
    Displayed in the meta description tag of the category page.

Meta keywords
    Displayed in the meta keywords tag of the category page.

.. note::

    You can use these placeholders in the fields:

    <name>
        The name of the category.

    <short-description>
        The short description of the category (only in meta keywords and meta description).

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _categories_management_portlets:

.. rst-class:: lfs-tab

Portlets tab
------------

.. image:: /images/manage_category_portlets.png
   :alt: The Portlets tab of a category

This tab is used to assign :term:`portlets` to the category.

Blocked parent slots
    By default the category inherits the portlets of its parent category. To block them, check the slots and click
    ``Save``.

To add, edit, delete and sort portlets see :ref:`Managing portlets <portlets_concepts_manage>`.

See also
========

* :ref:`Categories in general <categories_concepts>`
* :ref:`Portlets in general <portlets_concepts>`

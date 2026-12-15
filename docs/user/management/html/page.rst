.. index:: Page, HTML

.. _pages_management:

=====
Pages
=====

This section describes the management interface for pages (``HTML / Pages``), e.g. imprint, terms and
conditions, or about us.

On the left are all pages (searchable by title), on the right the selected page with its tabs.

Site Actions
============

Add Page
    Adds a page with its ``Title`` and ``Slug``. The slug is filled from the title while you type it; once you
    change the slug yourself, it stays as you wrote it.

Delete Page
    Deletes the selected page, after a confirmation.

View in shop
    Opens the page in the shop, in a new tab.

.. note::

    The shop lists pages by their position. The position is not part of the management interface; change
    it in Django's admin (``/admin/``, ``Page / Pages``).

Root
====

The first entry of the list, ``Root``, is the root of all pages. It has only the ``Portlets`` tab: its portlets
are inherited by all pages; it cannot be deleted. The root is the page with an empty slug, which LFS creates when the shop is set up. A shop
without it (for example after an import) has no ``Root`` entry; its pages inherit the portlets of the shop.

.. _pages_management_tabs:

Tabs
====

A page has these tabs, from left to right:

* :ref:`Data <pages_management_data>` (not for ``Root``)
* :ref:`SEO <pages_management_seo>` (not for ``Root``)
* :ref:`Portlets <pages_management_portlets>`

.. _pages_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_page_data.png
   :alt: The Data tab of a page

Active
    Only active pages are displayed in the shop.

Title
    The title of the page, displayed on top of the page and in the title tag.

Slug
    The unique last part of the page's URL.

Exclude from navigation
    If checked, the page is not listed in the overview of all pages and in the pages portlet.

Short text
    A short text of the page, displayed in overviews.

Text
    The main text of the page.

.. index:: pair: File; Downloadable

File
    A file for download. Drop it on the upload area or click it to choose one; it is stored with ``Save``. If a
    file has been uploaded, the page shows a download link below the text.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _pages_management_seo:

.. rst-class:: lfs-tab

SEO tab
-------

.. image:: /images/manage_page_seo.png
   :alt: The SEO tab of a page

This tab is used to optimize the page for search engines. As soon as you change a field, ``Save`` and ``Cancel``
appear at the bottom of the screen: ``Save`` saves the changes, ``Cancel`` discards them.

Meta title
    Displayed in the title tag of the page. The default is ``<title>``, the title of the page.

Meta description
    Displayed in the meta description tag of the page.

Meta keywords
    Displayed in the meta keywords tag of the page.

.. note::

    You can use these placeholders in the fields:

    <title>
        The title of the page.

    <short-text>
        The short text of the page (only in meta keywords and meta description).

.. _pages_management_portlets:

.. rst-class:: lfs-tab

Portlets tab
------------

.. image:: /images/manage_page_portlets.png
   :alt: The Portlets tab of a page

This tab is used to assign :term:`portlets` to the page.

Blocked parent slots
    By default a page inherits the portlets of the root. To block them, check the slots and click ``Save``.

To add, edit, delete and sort portlets see :ref:`Managing portlets <portlets_concepts_manage>`.

See Also
========

* :ref:`Pages in general <pages_concepts>`
* :ref:`Portlets in general <portlets_concepts>`

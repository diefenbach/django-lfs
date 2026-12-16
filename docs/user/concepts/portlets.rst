.. index:: Portlets

.. _portlets_concepts:

========
Portlets
========

This section describes the concept of portlets in general and the default
portlets in detail.

Overview
========

A Portlet is a piece of arbitrary information which can be assigned to every
object, like shop, products, categories and pages. They are displayed in
:term:`slots`. A slot can have an arbitrary amount of Portlets. LFS ships with a
left and a right slot and several default portlets. By default portlets are
inherited from parent objects but it is also possible to block parent portlets
per slot.

The default theme shows a slot as a sidebar only when it has portlets. ``lfs_init`` assigns none: the
theme navigates with its menu, so a new shop has no sidebars until you add portlets, e.g. the filter (see
:doc:`/user/howtos/how_to_filters`).

The portlets that list products (Featured Products, For Sale, Latest Products, Recent Products, Related Products and
Topseller) show one row per product in the default theme: a small image (a neutral placeholder for a product without
one), the name in at most two lines and below it one line with the price as on the category page, including "from"
prices. For a product for sale the sale price comes first, then the former price, small and struck through, and a
badge with the discount in whole percent. The price unit follows the price unless it only counts pieces ("Stück",
"Stk.", "pcs.", "piece"); the base price stands small on a line of its own. The whole row links to the product. The
note on VAT stands once below the rows; when the products of a portlet differ in it, both notes stand there.

The inheritance path for categories and products is::

    shop > category > sub category > product

The inheritance path for pages is::

    shop > page root > page

.. _portlets_concepts_manage:

Managing portlets
=================

The shop, categories, products, pages and manufacturers have a ``Portlets`` tab in the management interface. It
works the same everywhere. Nothing on it is stored at once: as soon as you change something, ``Save`` and ``Cancel``
appear at the bottom of the screen. ``Save`` stores all changes of the tab together, ``Cancel`` discards them and
shows the stored portlets again. Leaving the page with unsaved changes asks first.

Blocked parent slots
    Shown only where portlets are inherited (categories, products, pages). Check the slots whose inherited portlets
    should not be displayed. The portlets assigned directly to the object are displayed nevertheless.

Slots
    Lists the portlets assigned directly to the object, per slot (``Left`` and ``Right``), with the icon of their
    type (pointing at it shows the type's name) and their title. Drag a portlet to change its position within the slot or to move it to the other slot.

    Above them, a slot lists the portlets the object inherits, in the order the shop shows them: from the parent
    category, the shop, the ``Root`` of the pages and so on, each with the object it is assigned to (``inherited
    from …``; the link opens that object's Portlets tab, where it is changed). While the slot is checked under
    ``Blocked parent slots``, the inherited portlets are struck through and marked ``Blocked``, already before you
    save.

Add new portlet
    Lists the portlet types, beside the slots (on a narrow screen below them). Drag a portlet type into a slot, to
    the place where the portlet belongs: the portlet is put there at once, marked ``New``, with the name of its type
    as ``Title`` and the default values of its other fields (see :ref:`portlets_concepts_default` below). To change
    them, edit it (see below), before or after you save. A portlet type that cannot do without input opens its
    dialog right away; the portlet types of LFS all can.

    Without a mouse, click a portlet type (or select it with the Tab key and press Enter or the space bar): the
    portlet goes to the end of the first slot. Drag it to another place before you save.

Edit a portlet
    Click the pencil beside the portlet. A dialog opens with the fields of the portlet type; change them and click
    ``Apply changes``. A field with an invalid value keeps the dialog open and shows the error. A stored portlet is marked
    ``Changed``. To move a portlet, drag it.

Remove a portlet
    Click the trash can beside the portlet: it is marked ``Will be deleted``; click again to keep it. A portlet added
    since the last save is taken out right away. ``Save`` lists the portlets it will delete and deletes them after
    ``Save and delete``. Only the portlet of this object is deleted; the portlets of other objects are not affected.

.. _portlets_concepts_default:

Default Portlets
================

This section describes all default portlets of LFS with their particular
settings and properties.

.. index:: Average Rating Portlet
   single: Portlet; Average Rating

.. _portlets_concepts_average_rating:

Average Rating
--------------

This portlet displays the average rating of a product.

Title
    The title of the portlet.

.. index:: Cart Portlet
   single: Portlet; Cart

.. _portlets_concepts_cart:

Cart
----

This portlet displays the cart of the shop.

Title
    The title of the portlet.

.. index:: Categories Portlet
   single: Portlet; Categories

.. _portlets_concepts_categories:

Categories Portlet
------------------

This portlet displays the category tree, which is the essential navigation for
the shop.

Title
    The title of the portlet.

Start Level
    The starting level of categories. If this is ``2`` the :term:`top level
    categories` are not displayed within the portlet. This can be useful if you
    want to display them in the horizontal menu.

Expand Level
    Expands the categories up to this level. If this is ``0`` only the current
    category will be expanded. If this is ``1`` all top level categories are
    expanded, etc.

.. note::

    :term:`top level categories` have level 1, their sub categories have Level
    2, etc.


.. index:: Delivery Time Portlet
   single: Portlet; Delivery Time

.. _portlets_concepts_delivery_time:

Delivery Time
-------------

This portlet displays the delivery time of a product.

Title
    The title of the portlet.

.. index:: Featured Products Portlet
   single: Portlet; Featured Product

.. _portlets_concepts_featured_products:

Featured Products
------------------

This portlet displays products, which are selected within :doc:`Marketing /
Featured products </user/management/marketing/featured>`

Title
    The title of the portlet.

Limit
    Only the given amount of products are displayed.

Use current category
    If this is checked only the featured product of the current category are
    displayed.

Slideshow
    If this is checked the products are displayed with a slideshow, i.e. a
    single product which is exchanged automatically). If this is unchecked all
    products are display at once.

.. index:: Filter Portlet
   single: Portlet; Filter

.. _portlets_concepts_filter:

Filter
-------

This portlet displays a filter portlet for a category.

Title
    The title of the portlet.

Show Product Filters:
    If this is checked product filters are displayed. To make this work properly
    the products assigned to the category must filterable properties and there
    must be values assigned to them.

Show price filters:
    If this is checked price filters are displayed (which are automatically
    calculated).

Show manufacturer filters:
    If this is checked the manufacturers of the products are offered as a filter.

.. index:: For Sale Portlet
   single: Portlet; For Sale

.. _portlets_concepts_for_sale:

For Sale
--------

This portlet displays products which are for sale.

Title
    The title of the portlet.

Limit
    Only the given amount of products are displayed.

Use current category
    If this is checked only the featured product of the current category
    are displayed.

Slideshow
    If this is checked the products are displayed via a slideshow, i.e. only
    one product at once which is exchanged automatically. If this is unchecked
    all products are display as a list.

.. index:: Latest Portlet
   single: Portlet; Latest

.. _portlets_concepts_latest_products:

Latest Products
---------------

Display the products that were recently added to the shop

Title
    The title of the portlet.

Limit
    Only the given amount of products are displayed.

Use current category
    If this is checked only the latest products of the current category are
    displayed.

Slideshow
    If this is checked the products are displayed with a slideshow, i.e. a
    single product which is exchanged automatically). If this is unchecked all
    products are display at once.

.. index:: Page Portlet
   single: Portlet; Page

.. _portlets_concepts_pages:

Pages
------

This portlet displays information pages.

Title
    The title of the portlet.

.. index:: Recent Portlet
   single: Portlet; Recent

.. _portlets_concepts_recent_products:

Recent Products
---------------

Display the recent visited products.

Title
    The title of the portlet.

.. index:: Related Portlet
   single: Portlet; Related

.. _portlets_concepts_related_products:

Related Products
----------------

This portlet displays related products of a product.

Title
    The title of the portlet.

.. index:: Text Portlet
   single: Portlet; Text

.. _portlets_concepts_text:

Text
----

This portlet displays arbitrary HTML.

Title
    The title of the portlet.

Text
    The text which is supposed to be displayed, written in the text editor like the descriptions of products and
    the texts of pages; its button ``Source code`` shows and changes the HTML directly.


.. index:: Top Seller Portlet
   single: Portlet; Top Seller

.. _portlets_concepts_top_seller:

Top Seller
----------

This portlet displays the top seller of the shop. Below them, the link ``All topseller`` leads to the page with all
top sellers chosen manually (see :ref:`Top seller <marketing_concepts_top_seller>`).

Title
    The title of the portlet.

Limit
    Only the given amount of products are displayed.


See Also
========

* :ref:`Shop Preferences <preferences_portlets>`
* :ref:`Categories Management Interface <categories_management_portlets>`
* :ref:`Products Management Interface <products_management_portlets>`

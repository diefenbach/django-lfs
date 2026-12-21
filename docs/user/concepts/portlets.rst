.. index:: Portlets

.. _portlets_concepts:

========
Portlets
========

Overview
========

A portlet is a box of information in the sidebar of the shop, for example the
cart, a filter or the top sellers. It can be assigned to the shop, products,
categories and pages. Portlets are displayed in :term:`slots`. A slot can have
any number of portlets. LFS ships with a left and a right slot and several
default portlets.

By default, portlets are inherited from parent objects. Parent portlets can also
be blocked per slot.

The default theme shows a slot as a sidebar only if it has portlets.
``lfs_init`` assigns none, because the theme navigates with its menu. So a new
shop has no sidebars until portlets are added, for example the filter (see
:doc:`/user/howtos/how_to_filters`).

Some portlets list products:

* Featured Products
* For Sale
* Latest Products
* Recent Products
* Related Products
* Topseller

In the default theme they show one row per product:

* a small image, or a neutral placeholder for a product without one;
* the name, in at most two lines;
* below it, one line with the price as on the category page, including "from"
  prices.

For a product for sale, the sale price comes first. The former price follows,
small and struck through. A badge shows the discount in whole percent.

The price unit follows the price, unless it only counts pieces ("Stück",
"Stk.", "pcs.", "piece"). The base price stands small on a line of its own. The
whole row links to the product.

The note on VAT stands once below the rows. If the products of a portlet differ
in it, both notes stand there.

The inheritance path for categories and products is::

    shop > category > sub category > product

A product inherits from its first category (in the order of the category tree),
not from the category the customer came from. A product in no category inherits
no portlets, not even the shop's. A variant inherits from its product.

The inheritance path for pages is::

    shop > page root > page

.. _portlets_concepts_manage:

Managing portlets
=================

The shop, categories, products, pages and manufacturers have a "Portlets" tab in
the management interface. It works the same everywhere.

Nothing on it is stored at once. As soon as something changes, "Save" and
"Cancel" appear at the bottom of the screen. "Save" stores all changes of the
tab together. "Cancel" discards them and shows the stored portlets again.
Leaving the page with unsaved changes asks first.

Blocked parent slots
    Shown only where portlets are inherited (categories, products, pages).
    Check the slots whose inherited portlets should not be displayed. The
    portlets assigned directly to the object are displayed anyway.

Slots
    Lists the portlets assigned directly to the object, per slot ("Left" and
    "Right"). Each portlet shows the icon of its type and its title. Pointing at
    the icon shows the type's name. Drag a portlet to change its position within
    the slot or to move it to the other slot.

    Above them, a slot lists the portlets the object inherits, in the order the
    shop shows them. They come from the parent category, the shop, the "Root" of
    the pages and so on. Each shows the object it is assigned to ("inherited
    from …"). The link opens that object's "Portlets" tab, where the portlet is
    changed.

    While the slot is checked under "Blocked parent slots", the inherited
    portlets are struck through and marked "Blocked". This shows already before
    saving.

Add new portlet
    Lists the portlet types beside the slots (below them on a narrow screen).
    Drag a portlet type into a slot, to the place where the portlet belongs.

    The portlet is put there at once and marked "New". Its "Title" is the name
    of its type. Its other fields have their default values (see
    :ref:`portlets_concepts_default` below). To change them, edit the portlet
    (see below), before or after saving.

    A portlet type that needs input opens its dialog right away. The portlet
    types of LFS all work without input.

    Without a mouse, click a portlet type, or select it with the Tab key and
    press Enter or the space bar. The portlet goes to the end of the first slot.
    Drag it to another place before saving.

Edit a portlet
    Click the pencil beside the portlet. A dialog opens with the fields of the
    portlet type. Change them and click "Apply changes".

    A field with an invalid value keeps the dialog open and shows the error. A
    stored portlet is marked "Changed". To move a portlet, drag it.

Remove a portlet
    Click the trash can beside the portlet. It is marked "Will be deleted".
    Click again to keep it. A portlet added since the last save is taken out
    right away.

    "Save" lists the portlets it will delete. It deletes them after "Save and
    delete". Only the portlet of this object is deleted. The portlets of other
    objects are not affected.

.. _portlets_concepts_default:

Default Portlets
================

LFS ships with the following default portlets.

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

Start level
    The level of categories the portlet starts with. With ``2``, the portlet
    does not display the :term:`top level categories`. This is useful if the
    horizontal menu displays them.

Expand level
    Expands the categories up to this level. With ``0``, only the current
    category is expanded. With ``1``, all top level categories are expanded, and
    so on.

.. note::

    :term:`top level categories` have level 1, their subcategories have level
    2, and so on.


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

This portlet displays the products selected under :doc:`Marketing /
Featured products </user/management/marketing/featured>`.

Title
    The title of the portlet.

Limit
    The maximum number of products to display.

Use current category
    If checked, only the featured products of the current category and its
    subcategories are displayed (on a product page: of its category).

Slideshow
    If checked, the products are displayed as a slideshow: one product at a
    time, changing automatically. If unchecked, all products are displayed at
    once.

.. index:: Filter Portlet
   single: Portlet; Filter

.. _portlets_concepts_filter:

Filter
-------

This portlet displays a filter for a category.

Title
    The title of the portlet.

Show product filters:
    If checked, product filters are displayed. For this to work, the products
    of the category must have filterable properties with values.

Show price filters:
    If checked, price filters are displayed. LFS calculates them
    automatically.

Show manufacturer filters:
    If checked, the manufacturers of the products are offered as a filter.

.. index:: For Sale Portlet
   single: Portlet; For Sale

.. _portlets_concepts_for_sale:

For Sale
--------

This portlet displays products which are for sale.

Title
    The title of the portlet.

Limit
    The maximum number of products to display.

Use current category
    If checked, only the products for sale of the current category and its
    subcategories are displayed (on a product page: of its category).

Slideshow
    If checked, the products are displayed as a slideshow: one product at a
    time, changing automatically. If unchecked, all products are displayed as a
    list.

.. index:: Latest Portlet
   single: Portlet; Latest

.. _portlets_concepts_latest_products:

Latest Products
---------------

Displays the products recently added to the shop.

Title
    The title of the portlet.

Limit
    The maximum number of products to display.

Use current category
    If checked, only the latest products of the current category and its
    subcategories are displayed (on a product page: of its category).

Slideshow
    If checked, the products are displayed as a slideshow: one product at a
    time, changing automatically. If unchecked, all products are displayed at
    once.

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

Displays the recently visited products.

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

This portlet displays any HTML.

Title
    The title of the portlet.

Text
    The text to display. It is written in the text editor, like the
    descriptions of products and the texts of pages. The editor's button
    "Source code" shows and changes the HTML directly.


.. index:: Top Seller Portlet
   single: Portlet; Top Seller

.. _portlets_concepts_top_seller:

Top Seller
----------

This portlet displays the top sellers of the shop. Below them, the link "All
topseller" leads to the page with all top sellers chosen manually (see
:ref:`Top seller <marketing_concepts_top_seller>`).

Title
    The title of the portlet.

Limit
    The maximum number of products to display.


See Also
========

* :ref:`Shop Preferences <preferences_portlets>`
* :ref:`Categories Management Interface <categories_management_portlets>`
* :ref:`Products Management Interface <products_management_portlets>`

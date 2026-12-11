.. index:: Category

.. _categories_concepts:

==========
Categories
==========

This section describes the concepts of categories.

Overview
========

Categories are used to structure the :doc:`products <products>` of the shop.

Every category can have either one or no parent category. In this way the
category tree is built, which serves as the essential navigation of the shop. If
a category has no parent category, it is considered a top level category.

Every category can have an arbitrary amount of products and/or sub categories.
What of these are displayed depends on the selected template (``Category with products`` or ``Category with
subcategories``).

Each category can have several assigned :doc:`portlets <portlets>`. By default
the portlets are inherited from the parent category or from the shop preferences
(in case of top level categories). This can be blocked per :term:`slot`.

In addition :doc:`static blocks <static_blocks>` can be assigned to a category, displayed above and below its
products or sub categories.

Product lists in the shop
=========================

A category page shows its products page by page, as many on a page as the category's format sets (product rows ×
product columns, taken from the parent category or the shop unless the category has its own). There are no page
numbers: when the visitor scrolls near the end of the list, the next page loads by itself, twice; after that a button
"Load more products" loads the next page on a click, so the footer of the page stays reachable. Above the button the
shop tells how many of the products the visitor has seen ("You have seen 24 of 80 products") and shows it as a bar.
At the end of the list the text, the bar and the button are gone. The number of all products of the list stands
beside the category's name.

How many products stand in a row depends on the width of the screen and on the portlet columns beside the list: two
on phones, up to four on a wide screen without portlets, three beside one portlet column and two between a left and
a right one. Product columns of 2 or more in the category's format are the most products in a row.

While the visitor scrolls, the address of the page follows the page of products in view, e.g. ``?start=3`` for the
third page. A reload, a shared link or the way back from a product therefore lands where the visitor was: the shop
shows the products up to that page, at most five pages, and scrolls to it. When the list does not reach back to the
first page, a link "To the start of the list" leads there. Changing the sorting starts the list at its first page
again.

The page of a manufacturer loads its products the same way. So do the search results, with as many products on a page
as the shop's format sets for categories; their address stays that of the search, so a reload starts at the top.

The search results come by relevance until the visitor chooses a sorting: first the products whose name contains the
search term, then those that match only elsewhere (descriptions, manufacturer, manufacturer's SKU); within both,
deliverable products before not deliverable ones, and otherwise the shop's default sorting. "Relevance" in the
sorting of the search page goes back to this order.

Please see the description of the :doc:`Category Management Interface </user/management/catalog/categories>`
in order to see more details of the information categories provide.

See Also
========

* :doc:`Category Management Interface </user/management/catalog/categories>`

.. index:: Category

.. _categories_concepts:

==========
Categories
==========

Overview
========

Categories sort the :doc:`products <products>` of the shop into groups, for
example "Garden furniture" with the subcategories "Tables" and "Chairs".

A category has one parent category or none. This builds the category tree,
which is the main navigation of the shop. A category without a parent category
is a top-level category.

A category can have any number of products and subcategories. The template
decides which of them the category page shows:

* "Category with products"
* "Category with subcategories"

A category can have several :doc:`portlets <portlets>`. By default, it inherits
the portlets of its parent category. Top-level categories inherit them from the
shop preferences. Inheritance can be blocked per :term:`slot`.

In addition, :doc:`static blocks <static_blocks>` can be assigned to a category.
They are displayed above and below its products or subcategories.

Product lists in the shop
=========================

A category page shows its products page by page. The category's format sets how
many products fit on a page: product rows × product columns. The format comes
from the parent category or the shop, unless the category has its own.

There are no page numbers:

* When the visitor scrolls near the end of the list, the next page loads by
  itself. This happens twice.
* After that, a button "Load more products" loads the next page on a click. So
  the footer of the page stays reachable.
* Above the button, the shop tells how many of the products the visitor has seen
  ("You have seen 24 of 80 products"). A bar shows the same.
* At the end of the list, the text, the bar and the button are gone.

The number of all products of the list stands beside the category's name, or
beside its description if it has one.

How many products stand in a row depends on the width of the screen and on the
portlet columns beside the list:

* two on phones;
* up to four on a wide screen without portlets;
* three beside one portlet column;
* two between a left and a right portlet column.

While the visitor scrolls, the address of the page follows the page of products
in view, for example ``?start=3`` for the third page. So a reload, a shared link
or the way back from a product lands where the visitor was. The shop shows the
products up to that page, at most five pages, and scrolls to it. If the list
does not reach back to the first page, a link "To the start of the list" leads
there. Changing the sorting starts the list at its first page again.

The page of a manufacturer loads its products the same way. So do the search
results. They show as many products on a page as the shop's format sets for
categories. Their address stays that of the search, so a reload starts at the
top.

The search results are sorted by relevance until the visitor chooses a sorting:

#. first the products whose name contains the search term;
#. then the products that match only elsewhere (descriptions, manufacturer,
   manufacturer's SKU, or the texts of its variants).

Within both groups, deliverable products come before products that are not
deliverable. Otherwise the shop's default sorting applies. "Relevance" in the
sorting of the search page returns to this order.

Details on the information of a category: see the :doc:`Category Management
Interface </user/management/catalog/categories>`.

See Also
========

* :doc:`Category Management Interface </user/management/catalog/categories>`

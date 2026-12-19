.. index:: Carousel

=======================
Carousel (lfs-carousel)
=======================

The carousel shows changing images on the start page of the shop, each with a title, a text and a link.

Installation
============

.. code-block:: python

    INSTALLED_APPS = [..., "lfs_carousel"]

    # urls.py
    from lfs_carousel.views import carousel

    urlpatterns += [path("carousel/", include(carousel.urls))]

Then run ``python manage.py migrate``.

Usage
=====

The add-on adds the tab "Carousel" under "Shop / Shop settings":

.. image:: /images/addon_carousel.png
   :alt: The Carousel tab of the shop preferences

#. Under "Upload New Items", select one or more images and click "Upload Images".
#. Under "Carousel Items", enter the "Title" and "URL" of each item, and its "Text" after clicking "Edit text". Drag
   the items into the order the shop shows them in. Click "Save".
#. To remove an item, click its trash button ("Delete"). It is marked "Will be deleted" and deleted with "Save".

The default theme shows each item as a card:

* The image is on the left, the title and text on the right. On phones the image is above the text.
* Arrows and bullets below the cards change the item.
* The items change on their own every five seconds. They stop:

  * while the visitor points at the carousel or uses it with the keyboard,
  * when the browser asks for reduced motion.

* Images are never cropped, so text in an image stays readable.
* Spacing from the editor is left out: empty paragraphs and line breaks at the start or end of the text.
* A link in a heading of the text is shown as a button.

Only users with the permission to manage the shop can change the carousel. The default theme shows it on the start
page. An own theme uses ``{% load lfs_carousel_tags %}`` and ``{% carousel_show shop %}``.

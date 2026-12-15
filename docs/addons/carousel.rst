.. index:: Carousel

=======================
Carousel (lfs-carousel)
=======================

A slider of images with a title, text and link on the start page of the shop.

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

Under ``Shop / Shop settings`` the add-on adds the tab ``Carousel``:

.. image:: /images/addon_carousel.png
   :alt: The Carousel tab of the shop preferences

#. Under ``Upload New Items``, select one or more images and click ``Upload Images``.
#. Under ``Carousel Items``, enter the ``Title``, ``Text``, ``URL`` and ``Position`` of each item and click ``Update
   Items``; select items and click ``Delete Selected`` to remove them.

The default theme shows each item as a card with the image on the left and the title and text on the right (on
phones the image above the text); arrows and bullets below the cards change the item, and the items change on their
own every five seconds unless the visitor points at the carousel, uses it with the keyboard or has asked the
browser for reduced motion. Images are never cropped, so text in an image stays readable. Spacing from the editor
(empty paragraphs and line breaks at the start or end of the text) is left out; a link in a heading of the text is
shown as a button.

Only users with the permission to manage the shop can change the carousel. The default theme shows it on the start page;
your own theme uses ``{% load lfs_carousel_tags %}`` and ``{% carousel_show shop %}``.

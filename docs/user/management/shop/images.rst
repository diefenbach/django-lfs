.. index:: Images, Global images

.. _global_images_management:

======
Images
======

This section describes the management interface for :ref:`global images <images_concepts_global_images>`
(``Content / Images``): images you can insert anywhere in the shop with the text editors, e.g. into pages, static
blocks, or descriptions.

.. _global_images_management_list:

.. image:: /images/manage_images_list.png
   :alt: The global images

The page shows all global images, the newest first; more images load while you scroll down, and the number above
them counts all images found. Search them by the beginning of their title, and click an image to see a preview with
its size.

Delete images
    Click the trash button of an image: it is marked ``Will be deleted``. Click again (``Undo``) to keep it.
    ``Select all`` marks all images shown so far; while all of them are marked, the button says ``Deselect all`` and
    takes the marks back. Nothing is deleted until you click ``Save`` at the bottom of the screen; ``Cancel`` takes
    the marks back. ``Save`` opens the dialog ``Delete images`` with the number of marked images. If texts still show
    some of them, the dialog says where (``Used in``: e.g. ``2 pages, 1 static block``): these texts would show a
    missing image. ``Delete images`` deletes them for good.

    The dialog finds the images in the texts written with the text editor: pages, static blocks, the descriptions of
    products, categories, manufacturers, payment and shipping methods, delivery times and taxes, the shop's
    description, and text portlets. An image used elsewhere, e.g. in a template of the theme, is not found.

.. _global_images_management_upload:

Upload images
    Below the images drop one or more image files (at most 10 MB each) on the upload area, or click it to choose
    them, and click ``Upload images``. A file that is no image is not stored; a message names it.

.. _global_images_management_insert:

Inserting an image into a text
==============================

The text editors of the management interface (e.g. of pages, static blocks, and the descriptions of products and
categories) insert global images with the dialog ``Select image``:

#. In the toolbar of the editor click the image button; the editor's dialog ``Insert/Edit Image`` opens.
#. Click the browse button beside ``Source``. The dialog ``Select image`` shows the global images; more load while you scroll down.
#. Search the image by its title or alternative text in ``Search images...``, and click the image to select it.
#. Click ``Insert``. The dialog closes and fills in the source, the title and the alternative description of the image.
#. Click ``Save`` in the editor's dialog to insert the image into the text.

See also
========

* :doc:`Images concept </user/concepts/images>`

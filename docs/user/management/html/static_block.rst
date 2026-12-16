.. index:: Static Block, HTML

.. _static_blocks_management:

=============
Static Blocks
=============

This section describes the management interface for :term:`static blocks <Static Block>` (``HTML / Static
blocks``): pieces of HTML you can show on the start page, on categories, and on products.

On the left are all static blocks (searchable by name), on the right the selected static block with its tabs.

.. _static-blocks-site-actions-label:

Site actions
============

Add Static Block
    Adds a static block.

Delete Static Block
    Deletes the selected static block, after a confirmation. It disappears from the start page, the categories and
    the products that display it.

Preview
    Shows the static block in a dialog.

.. _static_blocks_management_tabs:

Tabs
====

A static block has these tabs, from left to right:

* :ref:`Data <static_blocks_management_data>`
* :ref:`Files <static_blocks_management_files>`

.. _static_blocks_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_static_block_data.png
   :alt: The Data tab of a static block

Name
    The name of the static block, used to select it, e.g. on the ``Data`` tab of a category.

HTML
    The content of the static block, written with the text editor.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

.. _static_blocks_management_files:

.. rst-class:: lfs-tab

Files tab
---------

.. image:: /images/manage_static_block_files.png
   :alt: The Files tab of a static block

Files attached to the static block are offered as ``Downloads`` where the static block appears on a product (in
the default theme a tab of its own on the product page); on the start page and on categories only the HTML is shown.
The product page lists them like the attachments of a product: each with its title (without a file extension
at its end, underscores shown as spaces) and the type and size of the file (``PDF · 1.2 MB``). A click downloads the
file.

Each file has a card: its name, which opens the file in a new tab, its type and size (``PDF · 156.5 KB``), and the
fields ``Title`` and ``Description``.

Upload files
    Under ``Upload files`` drop one or more files on the upload area, or click it to choose them: they are uploaded
    at once and appear at the end of the list. Each gets a title made from its file name, without the extension and
    with underscores as spaces (``MW_Bauplan_2021.pdf`` gives ``MW Bauplan 2021``); change it as you like.

Sort files
    Drag a card to its new place, or move the focus to its handle and press Alt+Arrow up or down.

Change files
    Change the ``Title`` or the ``Description``.

Delete files
    Click the trash button of a file: it is marked ``Will be deleted``. Click again (``Undo``) to keep it.

Nothing is stored until you click ``Save`` at the bottom of the screen; ``Cancel`` brings back the stored files. If
files are marked for deletion, LFS asks before deleting them: ``Save and delete`` saves and deletes them for good.

See also
========

* :doc:`Static Blocks </user/concepts/static_blocks>`

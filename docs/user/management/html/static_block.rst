.. index:: Static Block, HTML

.. _static_blocks_management:

=============
Static Blocks
=============

:term:`Static blocks <Static Block>` are pieces of HTML that appear in several places of the shop, for example a
note on shipping above the products of a category. They can be shown on the start page, on categories and on
products. The default theme shows the first three static blocks in the footer of every page, with their name as
heading. They are added and changed under "Content" > "Static blocks".

On the left are all static blocks, searchable by name. On the right is the selected static block with its tabs.

.. _static-blocks-site-actions-label:

Site actions
============

Add static block
    Adds a static block.

Delete static block
    Deletes the selected static block, after a confirmation. It disappears from the start page, the categories and
    the products that display it, and from the footer.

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
    The name of the static block. It is used to select the block, e.g. on the "Data" tab of a category. In the
    footer of the default theme, it is the heading of the block.

HTML
    The content of the static block, written with the text editor.

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

.. _static_blocks_management_files:

.. rst-class:: lfs-tab

Files tab
---------

.. image:: /images/manage_static_block_files.png
   :alt: The Files tab of a static block

Where the static block appears on a product, its files are offered as "Downloads". In the default theme this is a
tab of its own on the product page. On the start page and on categories only the HTML is shown.

The product page lists the files like the attachments of a product. Each shows its title and the type and size of
the file (``PDF · 1.2 MB``). The title is shown without a file extension at its end, and underscores are shown as
spaces. A click downloads the file.

Each file has a card with:

- its name, which opens the file in a new tab,
- its type and size (``PDF · 156.5 KB``),
- the fields "Title" and "Description".

Upload files
    Under "Upload files", drop one or more files on the upload area, or click the area to choose them. They are
    uploaded at once and appear at the end of the list. Each gets a title made from its file name, without the
    extension and with underscores as spaces (``MW_Bauplan_2021.pdf`` gives ``MW Bauplan 2021``). The title can be
    changed as needed.

Sort files
    Drag a card to its new place, or move the focus to its handle and press Alt+Arrow up or down.

Change files
    Change the "Title" or the "Description".

Delete files
    Click the trash button of a file. It is marked "Will be deleted". Click again ("Undo") to keep it.

Nothing is stored before clicking "Save" at the bottom of the screen. "Cancel" brings back the stored files. If
files are marked for deletion, LFS asks before deleting them. "Save and delete" saves and deletes them for good.

See also
========

* :doc:`Static Blocks </user/concepts/static_blocks>`

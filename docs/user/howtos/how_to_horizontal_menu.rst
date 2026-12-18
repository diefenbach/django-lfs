============================
How To Add a Horizontal Menu
============================

The menu at the top of the default theme shows the top-level categories. Add a
category under "Catalog" / "Categories" and uncheck "Exclude from navigation".
The category then appears in the menu. The order follows the category tree. Drag
the categories there to change it.

Further links are :ref:`actions <actions_management>`. The default theme shows
the actions of the group ``Footer`` in the footer:

#. Go to "Shop" / "Actions" and click "Add action".

#. Enter the text of the link under "Title". Enter its target under "Link":

   * a path of the shop such as ``/page/about-us/``
   * a full URL
   * a ``mailto:`` link

   Select the "Group" ``Footer`` and add the action.

#. Check "Active" and click "Save". Only active actions are shown.

#. To change the order, drag the actions in the list on the left.

.. note::

    The default theme does not show the actions of the group ``Tabs``, for example ``Contact``, which ``lfs_init``
    creates. A custom theme can show them with the template tag ``{% actions Tabs %}`` from ``lfs_tags``.

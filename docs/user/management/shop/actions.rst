.. index:: Action

.. _actions_management:

=======
Actions
=======

:ref:`Actions <actions_concepts>` are the links in the menus of the shop, for example "Imprint" in the footer. They
are added and changed under "Shop" > "Actions".

On the left are all actions, by group. On the right is the selected action.

Site Actions
============

Add action
    Opens a dialog to add an action with "Active", "Title", "Link" and "Group". Only active actions are shown in the
    shop, and "Active" is off at first. The group is "Footer" for the footer, or a group a developer has added for
    the theme.

Delete action
    Deletes the selected action, after a confirmation.

View in shop
    Opens the shop in a new tab.

Sort actions
    Drag an action in the list on the left to its new position, also into the other group. The new order is stored
    at once. If that fails, an error message appears, and the list shows the stored order again.

Search
    Filters the list by title.

.. rst-class:: lfs-tab

Data tab
========

.. image:: /images/manage_action_data.png
   :alt: The Data tab of an action

Active
    Only active actions are displayed in the shop.

Title
    The title of the action, displayed in the shop.

Link
    The target of the action, one of:

    * a path of the shop, e.g. ``/page/imprint/``
    * a full URL
    * a ``mailto:`` link

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

See also
========

* :ref:`General about actions <actions_concepts>`
* :ref:`How to add own action groups <how_to_add_own_action_groups>`

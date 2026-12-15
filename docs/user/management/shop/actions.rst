.. index:: Action

.. _actions_management:

=======
Actions
=======

This section describes the management interface for :ref:`actions <actions_concepts>` (``Shop / Actions``): the
links of the shop's menus, e.g. in the tabs at the top or in the footer.

On the left are all actions, by group; on the right the selected action.

Site Actions
============

Add action
    Opens a dialog to add an action: its ``Title``, ``Link`` and ``Group`` (``Tabs`` for the menu at the top,
    ``Footer`` for the footer).

Delete action
    Deletes the selected action, after a confirmation.

View in shop
    Opens the shop in a new tab.

Sort actions
    Drag an action in the list on the left to its new position, also into the other group. The new order is stored
    at once. If that fails, an error message appears and the list shows the stored order again.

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
    The target of the action: a path of the shop (e.g. ``/page/imprint/``), a full URL, or a ``mailto:`` link.

As soon as you change a field, ``Save`` and ``Cancel`` appear at the bottom of the screen: ``Save`` saves the
changes, ``Cancel`` discards them.

See also
========

* :ref:`General about actions <actions_concepts>`
* :ref:`How to add own action groups <how_to_add_own_action_groups>`

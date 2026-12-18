.. _how_to_add_own_action_groups:

=================================
How to add your own action groups
=================================

Overview
========

An action group is a list of links (actions) that a theme shows in one place, for instance in the footer or in a
sidebar. LFS creates one group, ``Footer``; it is the only group the default theme shows. In this how-to you will
learn how to add your own group and show its actions in your theme.

The work is split three ways:

* the developer creates the group, in code: the management interface cannot add, rename or delete groups;
* the shop manager maintains the actions of the group in ``Shop / Actions``;
* the theme shows the actions of the group with the template tag ``actions``.

Add a new action group
======================

Create the group with a data migration in your own app, so that every installation of your shop gets it:

.. code-block:: python

    from django.db import migrations


    def add_sidebar(apps, schema_editor):
        ActionGroup = apps.get_model("core", "ActionGroup")
        ActionGroup.objects.get_or_create(name="Sidebar")


    class Migration(migrations.Migration):
        dependencies = [("core", "0012_prefill_shop_shipping_costs_page")]

        operations = [migrations.RunPython(add_sidebar, migrations.RunPython.noop)]

For a single shop, the Django shell does the same::

    $ python manage.py shell -c "from lfs.core.models import ActionGroup; ActionGroup.objects.get_or_create(name='Sidebar')"

The name has to be unique and must not contain spaces, since the template tag takes it as a single word.

Add actions to the group
========================

1. Go to ``Shop / Actions``.

2. Click the ``Add action`` button.

3. Enter the title and the link, select your new group, and click ``Add action``.

4. Check ``Active`` and click ``Save``.

Display the actions in your templates
=====================================

The tag ``{% actions <name> %}`` of ``lfs_tags`` renders nothing itself: it puts the active actions of the group
into the template context as ``actions``, ordered by their position. Each action has the attributes ``title`` and
``link``. Loop over them where the links belong:

.. code-block:: html+django

    {% load lfs_tags %}

    {% actions Sidebar %}
    {% if actions %}
        <nav aria-label="Sidebar">
            {% for action in actions %}
                <a href="{{ action.link }}">{{ action.title }}</a>
            {% endfor %}
        </nav>
    {% endif %}

The name is written without quotes. A group that does not exist, or has no active actions, gives an empty list.
``actions`` replaces a variable of that name set before, so call the tag right before the loop.

The default theme calls ``{% actions Footer %}`` in ``lfs/base.html``. To show a group of your own, override that
template, or the template of the place where the links belong, in your theme.

See also
========

* :ref:`Actions in general <actions_concepts>`
* :ref:`Actions management interface <actions_management>`

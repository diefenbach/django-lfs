.. index:: Dark mode, Colour mode

.. _colour_modes:

===================================================
How to make management templates work in dark mode
===================================================

The management interface has a light and a dark mode (see :ref:`dashboard_colour_mode`). It uses the colour modes
of Bootstrap 5.3.

* An inline script at the top of ``manage/base.html`` sets ``data-bs-theme="light"`` or ``data-bs-theme="dark"`` on
  ``<html>`` before the page is drawn. It follows the manager's choice in the user menu. Without a choice, it follows
  the system's ``prefers-color-scheme``.
* The choice is kept in the browser's ``localStorage`` under ``lfs-manage-theme`` (``light`` or ``dark``). No entry
  means "follow the system".
* ``lfs/manage/static/lfs/manage/js/shared.js`` keeps the attribute in step with the menu and with a change of the
  system's mode.

Bootstrap switches its own colours with the attribute. A template of an add-on (a tab, a dashboard tile, a portlet
form, ...) works in both modes when it takes its colours from Bootstrap instead of naming them.

Classes
=======

Use the classes that follow the mode:

================================== =====================================================
Instead of                         use
================================== =====================================================
``bg-white``                       ``bg-body``
``bg-light``                       ``bg-body-tertiary``
``text-dark``                      ``text-body`` (or ``text-body-emphasis``)
``text-muted``                     ``text-body-secondary``
``text-bg-light`` (badges)         ``bg-body-tertiary text-body``
``table-light`` (table heads)      no class, or ``bg-body-tertiary`` on the cells
================================== =====================================================

``bg-primary-subtle``, ``text-primary-emphasis``, ``border``, ``card``, ``alert-*``, ``btn-*`` and the other
components of Bootstrap work in both modes as they are.

CSS
===

In a stylesheet, take colours from Bootstrap's CSS variables instead of fixed values such as ``white``, ``#fff``,
``#f8f9fa`` or ``#495057``:

.. code-block:: css

    .my-addon-box {
        background-color: var(--bs-body-bg);       /* the page */
        color: var(--bs-body-color);
        border: 1px solid var(--bs-border-color);
    }

    .my-addon-box .hint {
        color: var(--bs-secondary-color);          /* muted text */
        background-color: var(--bs-tertiary-bg);   /* a slightly set-off area */
    }

    .my-addon-box .accent {
        color: var(--bs-link-color);               /* the management's pine, lighter in dark mode */
        border-color: var(--bs-primary);
    }

``--bs-primary`` is the management's pine. In dark mode, LFS gives it a lighter shade. So buttons, active list entries
and chart bars stand out from the dark page. Links take ``--bs-link-color``. For the rare rule that only dark mode
needs, select the attribute:

.. code-block:: css

    [data-bs-theme="dark"] .my-addon-box {
        box-shadow: 0 0.5rem 1rem rgba(0, 0, 0, 0.5);
    }

Inline ``style`` attributes and SVG charts follow the same rule, as the charts of the dashboard do:
``fill="var(--bs-primary)"``, ``stroke="var(--bs-border-color)"``.

Text editors
============

In dark mode, ``shared.js`` gives every TinyMCE editor of a management page the dark skin and content colours. It uses
``tinymce.overrideDefaults``. This also covers an editor that an add-on starts with its own ``tinymce.init``. Do not
set ``skin`` or ``content_css`` in the add-on, or the editor stays light on a dark page. A change of the mode reaches
the editors on the next page.

Older templates
===============

Some add-ons were written before the dark mode. To keep them readable, the management shows ``bg-white``,
``bg-light``, ``text-dark`` and ``table-light`` in dark mode with the dark colours. This is a stopgap. Fixed colours
in an add-on's own CSS are not covered. The classes above are the way to go.

To check a template, choose "Dark" in the user menu. Look for white boxes, light text on light ground and borders
that disappear.

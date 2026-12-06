=====================
How to create a theme
=====================

In this how-to you will learn how to change the look of a shop: its templates and its CSS.

The storefront of LFS comes from its default theme, the app ``lfs.theme``, which is part of ``LFS_APPS``: templates
under ``templates/lfs/`` and static files under ``static/lfs_theme/``. Django uses the first template it finds with
a given path, so a template with the same path in your project or in your own theme replaces the one of the default
theme. Everything you do not replace stays as it is.

Find the templates
==================

Look up where the default theme is installed::

    $ python -c "import lfs.theme, os; print(os.path.dirname(lfs.theme.__file__))"

Its ``templates/lfs/`` folder holds all storefront templates, for instance ``base.html`` (the frame of every page)
and ``portlets/cart.html`` (the cart portlet).

Small changes: templates in the project
=======================================

For a few changes, put the templates into the project's template folder. lfs-starter has one, ``templates/``; in
another project add it to ``DIRS`` in ``TEMPLATES``. Copy the template you want to change there, keeping its path
below ``templates/``, and adapt it::

    templates
        lfs
            portlets
                cart.html

Your own theme
==============

For a larger redesign, or to use it in several shops, create a theme of its own: a Django app with templates and
static files.

#. Create the app with this structure::

    mytheme
        __init__.py
        templates
            lfs
        static
            mytheme

#. Register it in ``INSTALLED_APPS`` **before** ``*LFS_APPS``, so its templates win. The default theme in
   ``LFS_APPS`` provides every template your theme does not replace::

    INSTALLED_APPS = [
        "mytheme",
        *LFS_APPS,
        ...
    ]

#. Copy the templates you want to change into ``mytheme/templates/lfs/``, keeping their paths, and adapt them::

    mytheme
        templates
            lfs
                base.html
                portlets
                    cart.html

Use your own CSS
================

#. Create a CSS file in your theme, e.g. ``mytheme/static/mytheme/mytheme.css``:

   .. code-block:: css

     .breadcrumb {
         color: red;
     }

#. Copy ``lfs/base.html`` into your theme (if you haven't done so already) and include your CSS after the one of
   the default theme, so your rules win:

   .. code-block:: html+django

     <link rel="stylesheet" href="{% static 'lfs_theme/css/lfs_theme.css' %}">
     <link rel="stylesheet" href="{% static 'mytheme/mytheme.css' %}">

   The default theme is built with `Bootstrap 5 <https://getbootstrap.com/>`_, so its classes and CSS variables are
   available in your templates and CSS.

#. In production, run ``python manage.py collectstatic`` after every change of a static file.

Change the colours
==================

The colours of the default theme live in one file, ``lfs/theme/static/lfs_theme/scss/_colors.scss``. Three builds
read it:

* the shop's Bootstrap and theme CSS (``lfs/theme/static/lfs_theme/vendor/bootstrap/bootstrap.min.css`` and
  ``css/lfs_theme.css``);
* the colours of the HTML mails (``lfs/theme/templates/lfs/mail/mail_colors.css``);
* the management's Bootstrap (``lfs/manage/static/lfs/manage/vendor/bootstrap/bootstrap.min.css``), built from
  ``lfs/manage/static/lfs/manage/scss/bootstrap-custom.scss``. The management takes over only the accent:
  ``$theme-primary`` (buttons, links, active menu items, focus), ``$theme-danger`` and ``$theme-success``. Its
  surfaces stay neutral, so the sand colours of the shop do not reach it. The management's own styles
  (``lfs/manage/static/lfs/manage/scss/``, built into ``css/main.css``) use Bootstrap's CSS variables, such as
  ``var(--bs-primary)``, and follow along.

After changing ``_colors.scss`` in a checkout of django-lfs, rebuild both, with Node.js installed::

    $ cd lfs/theme && npm install && npm run build:css
    $ cd ../manage && npm install && npm run build:css

Keep the accent colours dark enough for white text: Bootstrap writes white on a button only when the contrast is at
least 4.5:1, and black otherwise.

.. note::

    The colours are taken over when the CSS is built, not while the shop runs. A theme of your own with other
    colours changes the shop only; the management keeps the colours of the default theme.

.. note::

    Templates you copy do not get the improvements of later LFS releases. Copy only the templates you really
    change, and compare them with the new version of LFS when you upgrade.

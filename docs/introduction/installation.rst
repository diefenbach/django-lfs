.. index:: Installation

============
Installation
============

Try LFS with Docker
===================

To look at LFS before installing it, start the demo image. It needs only `Docker <https://www.docker.com/>`_::

    $ docker run --rm --pull=always -p 8000:8000 ghcr.io/diefenbach/lfs

Then open http://localhost:8000/ for a shop with demo categories, products, and pages, and
http://localhost:8000/manage/dashboard/ for the management interface (user ``admin``, password ``admin``). Stop it
with Ctrl+C; every start begins with the same fresh demo shop, so your changes are lost. For a shop in another
language, add ``-e DJANGO_LANGUAGE_CODE=de``.

The image is for trying LFS only: it runs with debug on, SQLite, and a known password. For a real shop, install LFS
as described below. The image is built from `lfs-docker <https://github.com/diefenbach/lfs-docker>`_.

Requirements
============

* Python 3.12 or newer
* Django 5.2 (installed with django-lfs)
* A database supported by Django. PostgreSQL is recommended for a shop in production: it locks a cart while its
  order is placed, so a change from another tab cannot slip in, and the search ignores accents (with
  ``django.contrib.postgres`` in ``INSTALLED_APPS``). SQLite has no such lock; it is fine to try LFS.

There are two ways to install LFS: start a new shop from the template lfs-starter (recommended), or add LFS to an
existing Django project.

New shop with lfs-starter
=========================

`lfs-starter <https://github.com/diefenbach/lfs-starter>`_ is a ready-made Django project with LFS, the default theme
and the standard add-ons. Its settings come from environment variables, so the same code runs locally and in
production. It uses `uv <https://docs.astral.sh/uv/>`_::

    $ git clone https://github.com/diefenbach/lfs-starter.git myshop && cd myshop
    $ cp .env.example .env
    $ uv sync
    $ uv run python manage.py migrate
    $ uv run python manage.py lfs_init
    $ uv run python manage.py createsuperuser
    $ uv run python manage.py runserver

Then open http://127.0.0.1:8000/ for the shop and http://127.0.0.1:8000/manage/dashboard/ for the management
interface (log in with the superuser). Without ``POSTGRES_DB`` in ``.env`` the shop uses SQLite.

Optional add-ons such as PayPal or Stripe are extras of the project, for example ``uv sync --extra stripe``. The
`README of lfs-starter <https://github.com/diefenbach/lfs-starter#readme>`_ lists them and the settings for
production.

Add LFS to an existing Django project
=====================================

#. Install LFS; it comes with its default theme::

    $ pip install django-lfs

#. Put the apps LFS needs into ``INSTALLED_APPS``. ``LFS_APPS`` contains the Django apps, LFS with its default
   theme, and the packages LFS depends on, in an order that works. Your own theme, if you have one, goes before them, so that
   its templates take precedence::

    from lfs.settings import LFS_APPS

    INSTALLED_APPS = [
        *LFS_APPS,
        # LFS add-ons and your own apps
    ]

#. Add the settings LFS relies on. ``lfs.settings`` provides the values that are the same in every LFS project as
   named constants, so you import them instead of copying them; paths, URLs and ``SITE_ID`` stay your own::

    from lfs.settings import (
        LFS_AUTHENTICATION_BACKENDS,
        LFS_CONTEXT_PROCESSORS,
        LFS_CRISPY_ALLOWED_TEMPLATE_PACKS,
        LFS_CRISPY_TEMPLATE_PACK,
        LFS_DEFAULT_AUTO_FIELD,
        LFS_REVIEWS_IS_REVIEWABLE,
        LFS_REVIEWS_MODELS,
        LFS_STATICFILES_FINDERS,
    )

    # Customers log in with their e-mail address.
    AUTHENTICATION_BACKENDS = LFS_AUTHENTICATION_BACKENDS
    LOGIN_URL = "/login/"
    LOGIN_REDIRECT_URL = "/manage/dashboard/"

    SITE_ID = 1

    # LFS's migrations use AutoField ids; with BigAutoField (the default of startproject) Django would want to
    # change every LFS table.
    DEFAULT_AUTO_FIELD = LFS_DEFAULT_AUTO_FIELD

    STATICFILES_FINDERS = LFS_STATICFILES_FINDERS
    STATIC_ROOT = BASE_DIR / "static"
    MEDIA_URL = "media/"
    MEDIA_ROOT = BASE_DIR / "media"

    CRISPY_ALLOWED_TEMPLATE_PACKS = LFS_CRISPY_ALLOWED_TEMPLATE_PACKS
    CRISPY_TEMPLATE_PACK = LFS_CRISPY_TEMPLATE_PACK

    # Without it, django-reviews lets no one review products.
    REVIEWS_MODELS = LFS_REVIEWS_MODELS
    # Only active products can be reviewed.
    REVIEWS_IS_REVIEWABLE = LFS_REVIEWS_IS_REVIEWABLE

   ``LFS_CONTEXT_PROCESSORS`` contains the context processors of Django (request, auth, messages) and LFS's own
   (``lfs.core.context_processors.main``). The shop and the management interface show their notices ("You have been
   logged in.", ...) with Django's messages framework, so keep ``django.contrib.messages.middleware.MessageMiddleware``
   in ``MIDDLEWARE``, as ``startproject`` sets it up::

    TEMPLATES = [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "DIRS": [],
            "APP_DIRS": True,
            "OPTIONS": {
                "context_processors": LFS_CONTEXT_PROCESSORS,
            },
        },
    ]

   To add a value of your own, extend the constant instead of changing it, for example
   ``"context_processors": [*LFS_CONTEXT_PROCESSORS, "myshop.context_processors.extra"]``.

   LFS has defaults for its own settings (price calculators, units, criteria, ...), so you only set those you want
   to change, for example ``LFS_CURRENCY = "EUR"``; see :doc:`/developer/settings`.

#. Add the URLs to the project's ``urls.py``::

    from django.conf import settings
    from django.conf.urls.static import static
    from django.contrib import admin
    from django.urls import include, path

    urlpatterns = [
        path("", include("lfs.core.urls")),
        path("manage/", include("lfs.manage.urls")),
        path("admin/", admin.site.urls),
        path("reviews/", include("reviews.urls")),
        path("captcha/", include("captcha.urls")),
    ]

    if settings.DEBUG:
        urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

#. Create the tables, the shop, and a user for the management interface, then start the development server::

    $ python manage.py migrate
    $ python manage.py lfs_init
    $ python manage.py createsuperuser
    $ python manage.py runserver

#. Open http://127.0.0.1:8000/ for the shop and http://127.0.0.1:8000/manage/dashboard/ for the management
   interface.

.. _installation_addons:

Add-ons
=======

Each add-on is a package of its own. Install it, add its app to ``INSTALLED_APPS`` after ``*LFS_APPS``, include its
URLs if it has any, and run ``python manage.py migrate``. :doc:`/addons/index` describes each add-on; the
``urls.py`` of lfs-starter shows all URLs.

=================== ======================== =========================================================
Package             App                      Purpose
=================== ======================== =========================================================
lfs-paypal          ``lfs_paypal``           Payment with PayPal
lfs-stripe          ``lfs_stripe``           Card payment with Stripe
lfs-bulk-prices     ``lfs_bulk_prices``      Price tiers by quantity
lfs-canonical       ``lfs_canonical``        Canonical URLs
lfs-cookie-consent  ``lfs_cookie_consent``   Cookie consent banner
lfs-gtm             ``lfs_gtm``              Google Tag Manager with Consent Mode (needs lfs-cookie-consent)
lfs-carousel        ``lfs_carousel``         Image carousel
lfs-samples         ``lfs_samples``          Product samples
=================== ======================== =========================================================

Production
==========

For running the shop on a server, see :doc:`production`.

What's next?
============

Move on to :doc:`getting_started`. If you are upgrading an existing shop, read :doc:`upgrade_notes` first. If something
does not work, see :doc:`/misc/trouble_shooting`.

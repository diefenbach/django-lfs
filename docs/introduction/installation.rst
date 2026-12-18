.. index:: Installation

============
Installation
============

There are two ways to start with LFS: try the demo image with Docker, or install LFS in a Django project for a real
shop.

Try LFS with Docker
===================

To look at LFS before installing it, start the demo image. It needs only `Docker <https://www.docker.com/>`_::

    $ docker run --rm --pull=always -p 8000:8000 ghcr.io/diefenbach/lfs

Then open http://localhost:8000/ for a shop with demo categories, products and pages. The management interface is
at http://localhost:8000/manage/dashboard/ (user ``admin``, password ``admin``). Stop the shop with Ctrl+C. Every
start begins with the same fresh demo shop, so all changes are lost. For a shop in another language, add
``-e DJANGO_LANGUAGE_CODE=de``.

The image is for trying LFS only. It runs with debug on, SQLite and a known password. For a real shop, install LFS
in a Django project as described below. The image is built from
`lfs-docker <https://github.com/diefenbach/lfs-docker>`_.

Requirements
============

* Python 3.12 or newer
* Django 5.2 (installed with django-lfs)
* A database supported by Django. PostgreSQL is recommended for a shop in production. It locks a cart while its
  order is placed, so a change from another tab cannot slip in. With ``django.contrib.postgres`` in
  ``INSTALLED_APPS``, the search also ignores accents. SQLite has no such lock, but it is fine for trying LFS.

Install LFS in a Django project
===============================

A shop with LFS is a Django project with LFS in it. The steps below create a new project. To add LFS to an existing
project, see :ref:`installation_existing_project`.

.. note::

    The named constants of ``lfs.settings`` used below (except ``LFS_APPS``) and the command ``lfs_seed`` are new in
    LFS 1.18.0. With an older version, write the values out. ``src/lfs/settings.py`` of 1.18.0 lists them.

#. Create a virtual environment, install LFS (it comes with its default theme), and create the project::

    $ python -m venv .venv
    $ source .venv/bin/activate
    $ pip install django-lfs
    $ django-admin startproject myshop .

#. Replace ``myshop/settings.py`` with the settings LFS needs. ``lfs.settings`` provides the values that are the same
   in every LFS project as named constants. Import them instead of copying them. Paths, URLs and ``SITE_ID`` stay the
   project's own. These settings are for the development computer. :doc:`production` describes what changes on a
   server::

    from pathlib import Path

    from lfs.settings import (
        LFS_APPS,
        LFS_AUTHENTICATION_BACKENDS,
        LFS_CONTEXT_PROCESSORS,
        LFS_CRISPY_ALLOWED_TEMPLATE_PACKS,
        LFS_CRISPY_TEMPLATE_PACK,
        LFS_DEFAULT_AUTO_FIELD,
        LFS_REVIEWS_IS_REVIEWABLE,
        LFS_REVIEWS_MODELS,
        LFS_STATICFILES_FINDERS,
    )

    BASE_DIR = Path(__file__).resolve().parent.parent

    # For your computer only; see "Production" for a server.
    DEBUG = True
    SECRET_KEY = "..."  # keep the key startproject generated
    ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

    INSTALLED_APPS = [
        # Your own theme goes here, before LFS_APPS, so that its templates take precedence.
        *LFS_APPS,
        # LFS add-ons and your own apps
    ]

    MIDDLEWARE = [
        "django.middleware.security.SecurityMiddleware",
        "django.contrib.sessions.middleware.SessionMiddleware",
        "django.middleware.common.CommonMiddleware",
        "django.middleware.csrf.CsrfViewMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
        "django.contrib.messages.middleware.MessageMiddleware",
        "django.middleware.clickjacking.XFrameOptionsMiddleware",
    ]

    ROOT_URLCONF = "myshop.urls"
    WSGI_APPLICATION = "myshop.wsgi.application"

    TEMPLATES = [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "DIRS": [BASE_DIR / "templates"],
            "APP_DIRS": True,
            "OPTIONS": {
                "context_processors": LFS_CONTEXT_PROCESSORS,
            },
        },
    ]

    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

    # LFS's migrations use AutoField ids; with BigAutoField (the default of startproject) Django would want to
    # change every LFS table.
    DEFAULT_AUTO_FIELD = LFS_DEFAULT_AUTO_FIELD

    AUTH_PASSWORD_VALIDATORS = [
        {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
        {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
        {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
        {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
    ]

    # Customers log in with their e-mail address.
    AUTHENTICATION_BACKENDS = LFS_AUTHENTICATION_BACKENDS
    LOGIN_URL = "/login/"
    LOGIN_REDIRECT_URL = "/manage/"

    LANGUAGE_CODE = "en"
    TIME_ZONE = "Europe/Berlin"
    USE_I18N = True
    USE_TZ = True

    SITE_ID = 1

    STATIC_URL = "static/"
    STATIC_ROOT = BASE_DIR / "static"
    STATICFILES_FINDERS = LFS_STATICFILES_FINDERS
    MEDIA_URL = "media/"
    MEDIA_ROOT = BASE_DIR / "media"

    # Mails (order confirmations, ...) are printed to the console instead of sent.
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

    CRISPY_ALLOWED_TEMPLATE_PACKS = LFS_CRISPY_ALLOWED_TEMPLATE_PACKS
    CRISPY_TEMPLATE_PACK = LFS_CRISPY_TEMPLATE_PACK

    # Reviews (django-reviews): which products may be reviewed, and how the review form behaves.
    REVIEWS_MODELS = LFS_REVIEWS_MODELS
    REVIEWS_IS_REVIEWABLE = LFS_REVIEWS_IS_REVIEWABLE
    REVIEWS_SHOW_PREVIEW = False
    REVIEWS_IS_NAME_REQUIRED = False
    REVIEWS_IS_EMAIL_REQUIRED = False
    REVIEWS_IS_MODERATED = False

   The folder ``templates/`` next to ``manage.py`` takes templates that change single pages of the theme (see
   :doc:`/developer/howtos/theme/index`). It may stay empty.

   ``LFS_CONTEXT_PROCESSORS`` contains Django's context processors (request, auth, messages) and LFS's own
   (``lfs.core.context_processors.main``). The shop and the management interface show their notices ("You have been
   logged in.", ...) with Django's messages framework. Keep ``django.contrib.messages.middleware.MessageMiddleware``
   in ``MIDDLEWARE`` for that.

   To add a value of the project's own, extend the constant instead of changing it, for example
   ``"context_processors": [*LFS_CONTEXT_PROCESSORS, "myshop.context_processors.extra"]``.

   LFS has defaults for its own settings (price calculators, units, criteria, ...). Set only those that should differ,
   for example ``LFS_CURRENCY = "EUR"``. :ref:`settings_reviews` describes the review settings,
   :doc:`/developer/settings` all others.

#. Replace ``myshop/urls.py`` with the URLs of the shop, the management interface (``manage/``), the reviews and
   Django's admin::

    from django.conf import settings
    from django.conf.urls.static import static
    from django.contrib import admin
    from django.urls import include, path

    urlpatterns = [
        path("", include("lfs.core.urls")),
        path("manage/", include("lfs.manage.urls")),
        path("reviews/", include("reviews.urls")),
        path("admin/", admin.site.urls),
    ]

    if settings.DEBUG:
        # On a server the web server serves the uploaded files.
        urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

#. Create the tables and the shop. ``lfs_init`` creates the shop, a delivery time, shipping and payment methods,
   pages and more. ``lfs_seed`` adds demo data: a small clothing shop with products, variants, pictures, reviews and
   orders. Leave it out for a shop that gets its own data. Then create a user for the management interface and start
   the development server::

    $ python manage.py migrate
    $ python manage.py lfs_init
    $ python manage.py lfs_seed
    $ python manage.py createsuperuser
    $ python manage.py runserver

#. Open http://127.0.0.1:8000/ for the shop. The management interface is at http://127.0.0.1:8000/manage/; log in
   with the user created above.

.. _installation_existing_project:

An existing Django project
--------------------------

LFS can also be added to an existing project. Take over the settings above that the project does not have yet. For
the others:

* ``INSTALLED_APPS``: add ``*LFS_APPS``. It contains the Django apps, LFS with its default theme and the packages
  LFS depends on, in an order that works. Remove the Django apps (``django.contrib.*``) that ``LFS_APPS`` already
  contains from the project's own list.
* ``TEMPLATES``: add LFS's context processors to the project's own, ``[*LFS_CONTEXT_PROCESSORS, ...]``.
* ``AUTHENTICATION_BACKENDS`` and ``STATICFILES_FINDERS``: use the constants, followed by the project's own backends
  and finders.
* ``DEFAULT_AUTO_FIELD`` must be ``LFS_DEFAULT_AUTO_FIELD`` (``AutoField``). Otherwise Django wants to change every
  LFS table. If the project's own apps use ``BigAutoField``, set it in their ``AppConfig`` (``default_auto_field``)
  instead.

Then add the URLs and run ``migrate`` and ``lfs_init`` as above. LFS takes the root of the site (``""``). To run
other pages next to it, put their URLs before ``include("lfs.core.urls")``.

.. _installation_addons:

Add-ons
=======

Each add-on is a package of its own. To install one:

#. Install the package (``pip install lfs-paypal``).
#. Add its app to ``INSTALLED_APPS`` after ``*LFS_APPS``.
#. Include its URLs, if it has any.
#. Set its settings.
#. Run ``python manage.py migrate``.

:doc:`/addons/index` describes each add-on and its settings. Install a payment add-on before running ``lfs_init``.
With lfs-paypal installed, ``lfs_init`` also creates the payment method "PayPal".

=================== ======================== =========================================================
Package             App                      Purpose
=================== ======================== =========================================================
lfs-paypal          ``lfs_paypal``           Payment with PayPal
lfs-stripe          ``lfs_stripe``           Card payment with Stripe
lfs-bulk-prices     ``lfs_bulk_prices``      Price tiers by quantity
lfs-canonical       ``lfs_canonical``        Canonical URLs
lfs-gtm             ``lfs_gtm``              Google Tag Manager with Consent Mode
lfs-carousel        ``lfs_carousel``         Image carousel
lfs-samples         ``lfs_samples``          Product samples
=================== ======================== =========================================================

The URLs of the add-ons go into ``urlpatterns`` in ``urls.py``. The URLs of lfs-carousel are on :doc:`its page
</addons/carousel>`. lfs-gtm has none::

    path("paypal/", include("lfs_paypal.urls")),
    path("stripe/", include("lfs_stripe.urls")),
    path("bulk-prices/", include("lfs_bulk_prices.urls")),
    path("canonical/", include("lfs_canonical.urls")),
    path("manage/samples/", include("lfs_samples.urls")),

Production
==========

For running the shop on a server, see :doc:`production`.

Developing LFS
==============

To work on LFS itself or on an add-on, clone django-lfs and run its sandbox. The sandbox is a shop with demo data
(new in 1.18.0). See :doc:`/developer/developing`.

What's next?
============

Continue with :doc:`getting_started`. To upgrade an existing shop, read the :doc:`upgrade_notes` first. If something
does not work, see :doc:`/misc/trouble_shooting`.

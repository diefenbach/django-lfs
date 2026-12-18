.. index:: Developing LFS

==============
Developing LFS
==============

To work on LFS itself, set up a checkout as below. To build a shop with LFS, see :doc:`/introduction/installation`.

Requirements: git, Python 3.12 or newer, and `uv <https://docs.astral.sh/uv/>`_.

Get the code and run the tests
==============================

#. Fork `django-lfs on GitHub <https://github.com/diefenbach/django-lfs>`_ and clone your fork::

    $ git clone https://github.com/<you>/django-lfs.git
    $ cd django-lfs

#. Install LFS with the tools for its tests (pytest, pytest-django, the default theme)::

    $ uv sync

#. Run the tests::

    $ uv run pytest -n auto

   :doc:`testing` describes the tests in more detail.

Run a shop with your checkout
=============================

The checkout comes with a sandbox. It is a small development shop in ``sandbox/`` that runs on the checkout. It is
filled with demo data from ``lfs_seed``: a clothing shop with products, variants, pictures, reviews and orders. The
sandbox is only in the repository, not in the package on PyPI.

#. Set up the sandbox in the checkout::

    $ bin/setup

   This does the following:

   * installs the dependencies,
   * creates the SQLite database ``sandbox/db.sqlite3``,
   * sets up a shop with ``lfs_init`` and fills it with ``lfs_seed``,
   * creates the user ``admin`` with the password ``admin``.

   ``bin/setup`` can run again at any time, for example after pulling new migrations. It migrates the database. It
   creates the shop, the demo data and the user only when they are missing.

   To start over, delete ``sandbox/db.sqlite3`` and ``sandbox/media/`` and run ``bin/setup`` again.
   ``bin/setup --empty`` leaves out the demo data, so the shop starts without products.

#. Start the sandbox::

    $ bin/run

   Then open http://127.0.0.1:8042/ for the shop and http://127.0.0.1:8042/manage/ for the management interface
   (user ``admin``, password ``admin``). ``PORT=8050 bin/run`` starts it on another port.

The sandbox is for development on the local computer only. It runs with these settings:

* debug on,
* a fixed secret key,
* the known password ``admin``,
* the development server on 127.0.0.1.

Mails are printed to the console. The settings are in ``sandbox/settings.py``. They import the values every LFS
project needs from ``lfs.settings``.

Every change in ``django-lfs`` shows up after a reload. The development server restarts itself when a Python file
changes.

Add-ons in the sandbox
----------------------

To work on an add-on:

#. Clone it next to ``django-lfs``.
#. Add it to the environment with uv.
#. Name its app in the environment variable ``SANDBOX_APPS``. Separate several apps by commas.

For lfs-carousel::

    $ cd ..
    $ git clone https://github.com/diefenbach/lfs-carousel.git
    $ cd django-lfs
    $ SANDBOX_APPS=lfs_carousel uv run --with-editable . --with-editable ../lfs-carousel bin/setup
    $ SANDBOX_APPS=lfs_carousel uv run --with-editable . --with-editable ../lfs-carousel bin/run

``bin/setup`` creates the add-on's tables. ``bin/run`` starts the sandbox with it.

``--with-editable .`` is needed because the add-on depends on django-lfs. Without it, uv installs django-lfs from PyPI
for the add-on, and that release hides the checkout.

The sandbox does not add the URLs of an add-on yet. Some add-ons have URLs of their own, e.g. lfs-carousel for its
management page, lfs-bulk-prices and lfs-stripe. They need their include in ``sandbox/urls.py``, as in a shop's
project. The add-on's page under :doc:`/addons/index` names it. For lfs-carousel::

    from lfs_carousel.views import carousel

    urlpatterns = [
        ...
        path("carousel/", include(carousel.urls)),
    ]

Keep this change local and do not commit it. The add-on's tests run in its own repository.

Your own development project
============================

To work on the core and several add-ons at once, or with settings of your own, set up a separate Django project next
to the cloned repositories instead of the sandbox. Its ``pyproject.toml`` takes every repository editable from its
checkout::

    [project]
    name = "lfs-workspace"
    version = "0"
    requires-python = ">=3.12"
    dependencies = ["django-lfs", "lfs-carousel", "lfs-paypal"]

    [tool.uv.sources]
    django-lfs = { path = "../django-lfs", editable = true }
    lfs-carousel = { path = "../lfs-carousel", editable = true }
    lfs-paypal = { path = "../lfs-paypal", editable = true }

Its settings import the values every LFS project needs from ``lfs.settings`` (``LFS_APPS``,
``LFS_AUTHENTICATION_BACKENDS``, ``LFS_CONTEXT_PROCESSORS``, ...). :doc:`/introduction/installation` describes them.
``sandbox/settings.py`` in the checkout is a complete example.

Then run ``uv sync``, ``uv run python manage.py migrate``, ``lfs_init`` and ``lfs_seed``. This gives a shop with demo
data. Every change in one of the repositories shows up there after a reload.

Contributing code
=================

Contributions of code are very welcome! Please read the following first:

#. Discuss new features in an `issue <https://github.com/diefenbach/django-lfs/issues>`_ first. We are reluctant to
   add new things. Every new feature should have a real use case.

#. Send the change as a pull request from a branch of your fork. Keep it to one concern. This makes it easier to
   review.

#. The code must be under a `permissive free software license
   <https://en.wikipedia.org/wiki/BSD_licenses>`_ like BSD. Otherwise we can't add it. Code under the GPL or another
   `copyleft license <https://en.wikipedia.org/wiki/Copyleft>`_ won't be added to the core.

#. Python code follows `PEP 8 <https://peps.python.org/pep-0008/>`_, with lines of up to 120 characters. Format and
   check the changed files with ``uv run ruff format <your files>`` and ``uv run ruff check <your files>``. The
   settings are in ``pyproject.toml``.

#. Every new feature and every bug fix comes with tests and, where users notice it, documentation.

#. Run the tests (``uv run pytest -n auto``). The change must add no failures.

#. New features shouldn't make LFS slower.

#. Add yourself to `CREDITS.txt <https://github.com/diefenbach/django-lfs/blob/main/CREDITS.txt>`_.

Contributing Translations
=========================

Please refer to :doc:`/misc/contributing_translations`.

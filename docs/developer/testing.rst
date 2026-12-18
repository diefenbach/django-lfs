.. index:: Testing LFS

===========
Testing LFS
===========

This section describes how to run the tests of LFS. Set up the checkout first (see :doc:`developing`).

Overview
========

The tests use `pytest <https://docs.pytest.org/>`_ with `pytest-django <https://pytest-django.readthedocs.io/>`_.
``uv sync`` installs them. The tests run against the settings in ``tests/settings.py``:

* LFS with the default theme,
* SQLite in memory,
* no optional add-ons.

Some features need an add-on, for instance lfs-paypal or lfs-gtm. Their tests are marked with
``lfs.tests.utils.requires_addon`` and skip themselves when the add-on is not installed.

Where the tests are:

* The tests of an app live in its folder ``tests/``, e.g. ``src/lfs/catalog/tests/test_products.py``.
* The tests of the management interface live in ``src/lfs/manage/tests/<area>/``.
* End-to-end tests in a browser are in ``tests_e2e/``. They run with ``bin/test-e2e``, with four workers in parallel.
  To watch the browser, run them in one process: ``bin/test-e2e -n 0 --headed --slowmo 500``.

``bin/check-package-data`` builds the package. It fails when a data file that git tracks under ``src/lfs`` is
missing from the wheel, e.g. a template or a static file. A new app's files are added to ``MANIFEST.in``. CI runs the
check on every pull request.

Examples
========

Test everything, on all CPU cores::

    $ uv run pytest -n auto

Test only the catalog::

    $ uv run pytest src/lfs/catalog

Run a single test without capturing the output (helpful for debugging it with ``breakpoint()``)::

    $ uv run pytest src/lfs/catalog/tests/test_catalog_views.py::TestProductPage::test_shows_an_active_product -s

Show the slowest tests::

    $ uv run pytest -n auto --durations=10

See also
========

* `pytest <https://docs.pytest.org/>`_
* `pytest-django <https://pytest-django.readthedocs.io/>`_
* `pytest-xdist <https://pytest-xdist.readthedocs.io/>`_ (``-n auto``)

# Contributing to LFS

Bug reports and pull requests are welcome in the [issue tracker](https://github.com/diefenbach/django-lfs/issues).
Please report security vulnerabilities privately instead, as described in the [security policy](SECURITY.md).

## Run LFS from a clone

A clone of this repository runs a shop with demo data, the sandbox in `sandbox/`. It needs
[uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/diefenbach/django-lfs.git
cd django-lfs
bin/setup
bin/run
```

Then open http://127.0.0.1:8042/ for the shop and http://127.0.0.1:8042/manage/ for the management interface (user
`admin`, password `admin`, for this local sandbox only).

After pulling new changes, run `bin/setup` again. It migrates the database and adds only what is missing.

```sh
git pull
bin/setup
```

To start over with a fresh shop:

```sh
rm -rf sandbox/db.sqlite3 sandbox/media/
bin/setup
```

To start with an empty shop, without the demo data:

```sh
rm -rf sandbox/db.sqlite3 sandbox/media/
bin/setup --empty
```

## Tests

The tests are written with pytest, pytest-django and factory_boy. End-to-end tests in `tests_e2e/` run whole journeys
through the shop and the management interface in a real browser with Playwright. For example, a manager adds a product
and a visitor finds it in the shop.

```sh
bin/test
bin/test-e2e
```

`bin/test` runs all tests except the end-to-end tests; `bin/test-e2e` runs those. See
[docs/developer/testing.rst](docs/developer/testing.rst) for details.

## Work on an add-on

Clone the add-on next to `django-lfs` and add it to the sandbox, for example lfs-carousel:

```sh
cd ..
git clone https://github.com/diefenbach/lfs-carousel.git
cd django-lfs
SANDBOX_APPS=lfs_carousel uv run --with-editable . --with-editable ../lfs-carousel bin/setup
SANDBOX_APPS=lfs_carousel uv run --with-editable . --with-editable ../lfs-carousel bin/run
```

An add-on with URLs of its own still needs its include in `sandbox/urls.py`. See
[docs/developer/developing.rst](docs/developer/developing.rst) for details.

## Documentation

The documentation is part of this repository, in the [docs](docs) folder, and is built with Sphinx. It exists in
English and German; [docs/README.md](docs/README.md) explains how to build it, the writing style and the translation.

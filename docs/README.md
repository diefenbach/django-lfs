# Django-LFS Documentation

This directory contains the Sphinx-based documentation for django-lfs.

## Quick Start

```bash
bin/docs
```

Builds the documentation and shows it at http://127.0.0.1:8040/; every change in `docs/` rebuilds it and reloads
the browser. Needs [uv](https://docs.astral.sh/uv/), which installs Sphinx on the fly.

To build once without the server, as `deploy-lfs-docs.sh` does:

```bash
uv run --no-project --with-requirements docs/requirements.txt python -m sphinx -b html docs docs/_build/html
```

The built documentation is in `docs/_build/html/index.html`.

## Available Commands

- `make help` - Show all available commands
- `make install` - Install required dependencies
- `make html` - Build HTML documentation
- `make clean` - Clean build directory
- `make spelling` - Check spelling (requires enchant library)
- `make linkcheck` - Check external links

## Requirements

- Python 3.12+
- Sphinx 8.2+
- sphinx-rtd-theme 3
- sphinxcontrib-spelling (optional, for spell checking)

`make html` must finish without warnings; `sphinx-build -W` checks that. The site at https://docs.django-lfs.com is
built from this folder.

## German Translation

The user documentation (`user/`) is also available in German. English stays the source; the German texts live in
one `.po` file per page in `locale/de/LC_MESSAGES/user/`. A paragraph without a translation shows in English, and so
does everything outside `user/` (introduction, add-ons, developer docs).

After changing an English page in `user/`, refresh the `.po` files and translate the new or changed entries (empty
`msgstr`, or marked `#, fuzzy`; remove the `fuzzy` flag once the translation fits again):

```bash
bin/docs-update-po
```

Build the German documentation (Sphinx compiles the `.mo` files on the way; they are not committed):

```bash
uv run --no-project --with-requirements docs/requirements.txt python -m sphinx -b html -D language=de docs docs/_build/html/de
```

The German build is meant to be served under `/de/` next to the English one (`https://docs.django-lfs.com/de/`);
the switch "English / Deutsch" at the top of every page (`_templates/breadcrumbs.html`) links to the same page in the
other language. Building it into `docs/_build/html/de` as above makes the switch work locally too.

## Theme

The documentation uses `sphinx-rtd-theme`. `_templates/layout.html` (sidebar header) and `_static/custom.css` (colours, fonts) give it the look of https://django-lfs.com; the fonts are self-hosted in `_static/fonts/`.

## Structure

- `conf.py` - Sphinx configuration
- `index.rst` - Main documentation index
- `requirements.txt` - Python dependencies
- `locale/` - German translation of the user documentation
- `Makefile` - Build commands
- `build_docs.py` - Python build script
- `_static/` - Static files (CSS, images)
- `_templates/` - Template overrides for the theme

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

The whole documentation is also available in German. English stays the source; the German texts live in one `.po`
file per page in `locale/de/LC_MESSAGES/`, in the same folders as the pages (`user/`, `introduction/`,
`developer/`, `addons/`, `misc/`). A paragraph without a translation shows in English. The release notes include
`HISTORY.txt`; Sphinx extracts its entries (versions, headings and every change) into
`locale/de/LC_MESSAGES/introduction/release_notes.po`, so they are translated there like any other page.
`HISTORY.txt` stays the single English source: with each release, and whenever a branch adds entries to it, run
`bin/docs-update-po` and translate the new entries.

After changing an English page, refresh the `.po` files and translate the new or changed entries (empty `msgstr`, or
marked `#, fuzzy`; remove the `fuzzy` flag once the translation fits again):

```bash
bin/docs-update-po
```

Two branches that both change a `.po` file (nearly every pull request adds a HISTORY entry, and so changes
`release_notes.po`) would conflict line by line although their entries do not. `bin/setup` registers the merge driver
`bin/po-merge` for all `.po` files (see `.gitattributes`): it merges them entry by entry, keeps the entries and
translations of both sides, merges the header field by field (a re-dated header alone is no change), and stops with
the usual conflict markers only when both sides changed the same entry or header field differently. Without `bin/setup`, register it once per clone:

```bash
python3 bin/po-merge --register
```

The registration names the driver by the absolute path of the clone's main checkout, not `bin/po-merge` relative to
the worktree: git's config is shared by all worktrees, and a worktree on a branch made before the driver has no
`bin/po-merge` of its own. If the driver is not there, the registered command falls back to `git merge-file`, which
leaves the usual conflict markers; without that fallback git would keep only one side of the file, without markers.

It works for local merges and rebases; GitHub's "Update branch" button does not use it.

Build the German documentation (Sphinx compiles the `.mo` files on the way; they are not committed):

```bash
uv run --no-project --with-requirements docs/requirements.txt python -m sphinx -b html -D language=de docs docs/_build/html/de
```

The German build is meant to be served under `/de/` next to the English one (`https://docs.django-lfs.com/de/`);
the switch "English / Deutsch" at the top of every page (`_templates/breadcrumbs.html`) links to the same page in the
other language. Building it into `docs/_build/html/de` as above makes the switch work locally too.

### Glossary

The German texts use the terms of the German management interface (`src/lfs/core/locale/de/LC_MESSAGES/django.po`), so
readers find the menu entries and buttons; they address the reader with "Sie".

| English | German |
| --- | --- |
| Management interface | Verwaltung |
| Site actions | Schaltflächen der Seite |
| Product / Variant / Configurable product | Produkt / Variante / Konfigurierbares Produkt |
| Product with variants / Base (product) | Produkt mit Varianten / Basisprodukt |
| Subtype | Produktart |
| Category / Top-level category | Kategorie / Hauptkategorie |
| Manufacturer | Hersteller |
| Property / Property group / Local property | Eigenschaft / Eigenschaftsgruppe / Lokale Eigenschaft |
| Select field / Text field / Float field | Auswahlfeld / Textfeld / Dezimalfeld |
| Criterion / Criteria | Kriterium / Kriterien |
| Shipping method | Versandart |
| Payment method | Zahlungsart |
| Delivery time | Lieferzeit |
| Product tax(es) / Customer tax(es) | Produktsteuer(n) / Kundensteuer(n) |
| Price calculator / Price includes tax / Price excludes tax | Preiskalkulator / Preis brutto / Preis netto |
| SKU | Artikelnummer |
| Stock | Lagerdaten |
| Static block | Statischer Block |
| Page | Seite |
| Action / Action group | Aktion / Aktionsgruppe |
| Portlet / Slot / Blocked parent slots | Portlet / Slot / Geblockte Slots |
| Accessories / Related products | Zubehör / Zugehörige Produkte |
| Discount / Voucher / Voucher group | Rabatt / Gutschein / Gutscheingruppe |
| Featured products | Herausgestellte Produkte |
| Topseller | Topseller |
| Rating mails / Review | Bewertungsmails / Bewertung |
| Cart / Order / Customer | Warenkorb / Bestellung / Kunde |
| Shop settings (Preferences) | Shop-Einstellungen |
| Utils / Environment / Tools (Miscellaneous) | Werkzeuge / Umgebung / Werkzeuge |
| Checkout | Kasse (tab in the preferences: Zur Kasse) |
| Overview / See also | Überblick / Siehe auch |
| Save / Cancel (the save pill at the bottom of the screen) | Speichern / Abbrechen |
| Data tab (heading of a tab's section) | Tab Daten |
| Created / Modified / Status changed | Erstellt am / Geändert am / Status geändert am |
| Total (money) / Quantity, count | Summe / Anzahl |
| Type / Email / Anonymous | Typ / E-Mail / Anonym |
| Delete (the object is gone) / Remove (only an assignment) | Löschen / Entfernen |
| Add → "X has been added." / Save → "X has been saved." | hinzufügen → „X wurde hinzugefügt.“ / Speichern → „X wurde gespeichert.“ |
| View in shop | Im Shop ansehen |

The terms in `glossary.rst` stay English in the German glossary (only their definitions are translated), because
`:term:` links resolve the term's text; a German paragraph links with its own label, e.g.
``:term:`Shop-Manager <shop manager>` ``.

Button and field names in ``…`` are given as the German interface shows them. Names that have no German
translation in the interface and example data (``Linen napkin``, ``Colour``) stay English.

## Theme

The documentation uses `sphinx-rtd-theme`. `_templates/layout.html` (sidebar header) and `_static/custom.css` (colours, fonts) give it the look of https://django-lfs.com; the fonts are self-hosted in `_static/fonts/`.

## Structure

- `conf.py` - Sphinx configuration
- `index.rst` - Main documentation index
- `requirements.txt` - Python dependencies
- `locale/` - German translation of the documentation
- `Makefile` - Build commands
- `build_docs.py` - Python build script
- `_static/` - Static files (CSS, images)
- `_templates/` - Template overrides for the theme

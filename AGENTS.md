# django-lfs agent rules

Project rules for coding agents working on django-lfs. They add to the maintainer's personal conventions and win
where the two disagree.

## Theme

- The Höhne shop themes (hig, hin, eh) are derived from the default theme in `lfs/theme`. When a change touches the
  theme (SCSS, templates, theme JavaScript), ask Kai whether to carry it over to the shop themes. On yes, do it in
  the same round with the same values: one branch and pull request per repository.

## Documentation

- Every new feature and every change in behaviour updates the documentation in the same pull request:
  - `docs/user/` for anything a shop owner or manager sees or does (management pages, shop behaviour);
  - `docs/developer/` for settings, APIs, signals, management commands, templates and template blocks;
  - `docs/introduction/upgrade_notes.rst` for anything an existing shop has to do when upgrading;
  - `HISTORY.txt` (Added / Changed / Fixed / Removed) for every user-visible change.
- The whole documentation exists in English and German: user docs, introduction (including the upgrade notes),
  developer docs, add-ons and the other pages. English (`.rst`) is the source; German lives in
  `docs/locale/de/LC_MESSAGES/` as Sphinx gettext `.po` files. After changing any English page, refresh the `.po`
  files and translate every new or changed entry (see `docs/README.md`); no untranslated or fuzzy entries may remain.
  This includes the entries of `HISTORY.txt`, which the release notes include: their German text is in
  `docs/locale/de/LC_MESSAGES/introduction/release_notes.po`. Use the terms of the German management interface
  (`src/lfs/core/locale/de/LC_MESSAGES/django.po`).
- New strings in code and templates get their German translation in `src/lfs/core/locale/de/LC_MESSAGES/django.po`
  (and a compiled `.mo`) in the same change.
- Architecture decisions are ADRs in `docs/adr/` (English Markdown, outside the Sphinx build, so without German
  translation).

## Tests

- A test that depends on the date or time fixes the clock itself (patch `time.time` with `mocker`, or set the stored
  datetimes explicitly) and compares dates in the shop's time zone (`Europe/Berlin` in `tests/settings.py`, via
  `django.utils.timezone.localtime`), never `datetime.date()` of a UTC datetime. A test must pass at every hour of the
  day: CI runs at night too, and a test that only fails around midnight blocks every merge for that time.

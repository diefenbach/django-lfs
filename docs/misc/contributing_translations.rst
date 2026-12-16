=========================
Contributing translations
=========================

LFS is translated with Django's translation system. Contributions are welcome as pull requests on GitHub.

Where the translations are
==========================

* django-lfs: one catalog for all its apps, ``src/lfs/core/locale/<language>/LC_MESSAGES/django.po``. It covers the
  management interface and the texts of LFS's Python code.
* The default theme: the texts of the shop, ``src/lfs/theme/locale/<language>/LC_MESSAGES/django.po``.

You need GNU gettext (``xgettext``, ``msgfmt``), e.g. ``brew install gettext`` or ``apt install gettext``, and a
checkout set up as described in :doc:`/developer/developing`.

Update and translate the catalog of django-lfs
==============================================

#. Collect the texts. The catalog lists its sources relative to ``src/lfs/``, so run ``makemessages`` there, using a
   temporary link to the catalog::

    $ cd src/lfs
    $ ln -s core/locale locale
    $ uv run django-admin makemessages -l de --ignore "*/tests/*" --ignore "node_modules/*"
    $ rm locale

   Replace ``de`` with your language. New texts get an empty ``msgstr``; changed ones are marked ``fuzzy``.

#. Translate ``src/lfs/core/locale/de/LC_MESSAGES/django.po`` with an editor such as Poedit, or any text editor: fill
   the empty ``msgstr`` entries and check the ``fuzzy`` ones (then remove the ``fuzzy`` flag).

#. Compile it and check the result in a shop that uses your checkout (see :doc:`/developer/developing`)::

    $ cd src/lfs/core
    $ uv run django-admin compilemessages -l de

#. Commit the ``.po`` and ``.mo`` files and open a pull request.

The texts of the management interface have the context ``manage``: ``{% translate "Save" context "manage" %}`` in
templates, ``pgettext("manage", "…")`` or ``pgettext_lazy("manage", "…")`` in Python. In the catalog they are entries
with ``msgctxt "manage"``. Apps installed before ``lfs.core``, such as the theme or Django's admin, have catalogs of
their own and would otherwise win for the same English text, so a new text of the management needs the context too;
a test checks that the management's templates use it. The same holds for the labels and help texts of the
management's forms and the error for a slug that is already taken: the forms set them with the context
(``Meta.labels``, ``Meta.help_texts``, ``Meta.error_messages``) instead of taking the model's ``verbose_name``, and a
test checks every form of the management. Texts of the shop have no context, so a theme can translate them its own
way.

For the default theme, run ``makemessages`` and ``compilemessages`` in ``src/lfs/theme``; its catalog is in the
usual place, so no link is needed.

See also
========

* `Translation in Django <https://docs.djangoproject.com/en/5.2/topics/i18n/translation/>`_

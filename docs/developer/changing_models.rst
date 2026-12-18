.. index:: Changing models

===============
Changing models
===============

This section describes how to change the models of LFS while developing LFS itself.

LFS uses Django's migrations. See `Migrations <https://docs.djangoproject.com/en/5.2/topics/migrations/>`_ in
Django's documentation.

#. Change the model, for instance add a field to a model in ``lfs.customer``.

#. Create the migration for the app::

    $ python manage.py makemigrations customer

#. Apply it::

    $ python manage.py migrate

#. Commit the migration together with the model change. It is created in the ``migrations/`` directory of the app.

Migrations must not depend on a shop's settings. Every shop runs the same migrations, whatever it has configured. If
a field takes its choices or default from a setting, the migration contains a fixed value, not the shop's value.

To check that the models and the migrations match, run::

    $ python manage.py makemigrations --check --dry-run

Do not change LFS's models in a shop. Put the shop's own models in its own app. Link to LFS's models from there, for
instance with a ``OneToOneField`` to ``lfs.catalog.models.Product``.

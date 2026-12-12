"""The migration that creates PostgreSQL's unaccent extension, which the search uses on PostgreSQL with
django.contrib.postgres; without it a fresh database answered every search with "function unaccent(...) does not
exist". On other databases it does nothing. The PostgreSQL path cannot run here (the tests use SQLite)."""

import importlib

import pytest
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder
from django.test.utils import CaptureQueriesContext

pytestmark = pytest.mark.django_db

migration = importlib.import_module("lfs.search.migrations.0001_unaccent_extension")


def test_the_migration_is_applied_with_the_others():
    applied = MigrationRecorder(connection).applied_migrations()

    assert ("search", "0001_unaccent_extension") in applied


def test_on_other_databases_than_postgresql_it_runs_nothing():
    # Not entered as a context: SQLite's schema editor refuses to start inside the test's transaction.
    with CaptureQueriesContext(connection) as queries:
        migration.create_unaccent_extension(None, connection.schema_editor())

    assert [q["sql"] for q in queries.captured_queries if "unaccent" in q["sql"].lower()] == []

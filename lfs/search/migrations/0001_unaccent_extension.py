"""Create PostgreSQL's unaccent extension, which the search uses on PostgreSQL with django.contrib.postgres
(``lfs.search.views._contains_lookup``). Nothing happens on other databases or where the extension exists already;
unapplying keeps the extension, which other code may use."""

from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.state import StateApps


def create_unaccent_extension(apps: StateApps | None, schema_editor: BaseDatabaseSchemaEditor) -> None:
    """Create the extension on PostgreSQL. The database user needs the right to create extensions, unless it exists."""
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("CREATE EXTENSION IF NOT EXISTS unaccent")


class Migration(migrations.Migration):
    dependencies: list[tuple[str, str]] = []

    operations = [migrations.RunPython(create_unaccent_extension, migrations.RunPython.noop)]

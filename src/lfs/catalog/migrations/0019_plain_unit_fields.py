"""The four unit fields of a product become plain CharFields: their choices no longer come from the settings but from
the Unit table, which the management forms read. Only the migration state changes; the columns stay as they are, so
nothing is done in the database (SQLite would otherwise rebuild the product table for nothing)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0018_seed_units"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name="product",
                    name="base_price_unit",
                    field=models.CharField(blank=True, default="", max_length=30, verbose_name="Base price unit"),
                ),
                migrations.AlterField(
                    model_name="product",
                    name="packing_unit_unit",
                    field=models.CharField(blank=True, default="", max_length=30, verbose_name="Packing unit"),
                ),
                migrations.AlterField(
                    model_name="product",
                    name="price_unit",
                    field=models.CharField(blank=True, max_length=20, verbose_name="Price unit"),
                ),
                migrations.AlterField(
                    model_name="product",
                    name="unit",
                    field=models.CharField(blank=True, max_length=20, verbose_name="Quantity field unit"),
                ),
            ],
        ),
    ]

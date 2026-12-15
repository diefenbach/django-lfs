"""Delete the variants of a product together with it, instead of leaving them behind without a parent. Changes
only what Django does on delete; the database schema stays the same."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0023_move_variant_reviews_to_parent"),
    ]

    operations = [
        migrations.AlterField(
            model_name="product",
            name="parent",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="variants",
                to="catalog.product",
                verbose_name="Parent",
            ),
        ),
    ]

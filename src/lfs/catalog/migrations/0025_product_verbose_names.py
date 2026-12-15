"""Give the product translated model names, so messages such as the duplicate slug error name it in the shop's
language. Changes only Django's model state; the database schema stays the same."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0024_delete_variants_with_their_parent"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="product",
            options={
                "ordering": ("name",),
                "verbose_name": "Product",
                "verbose_name_plural": "Products",
            },
        ),
    ]

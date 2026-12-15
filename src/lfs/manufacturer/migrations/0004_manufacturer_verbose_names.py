"""Give the manufacturer translated model names, so messages such as the duplicate slug error name it in the shop's
language. Changes only Django's model state; the database schema stays the same."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("manufacturer", "0003_alter_manufacturer_image_and_more"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="manufacturer",
            options={
                "ordering": ("name",),
                "verbose_name": "Manufacturer",
                "verbose_name_plural": "Manufacturers",
            },
        ),
    ]

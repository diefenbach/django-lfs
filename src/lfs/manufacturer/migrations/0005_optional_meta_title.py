"""Make the meta title of manufacturers optional; the shop shows the name instead. Stored values stay as they are."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("manufacturer", "0004_manufacturer_verbose_names"),
    ]

    operations = [
        migrations.AlterField(
            model_name="manufacturer",
            name="meta_title",
            field=models.CharField(blank=True, default="<name>", max_length=100, verbose_name="Meta title"),
        ),
    ]

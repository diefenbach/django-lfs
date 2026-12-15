"""Make the meta title of categories optional (the shop shows the name instead) and let a product's meta title hold
100 characters like those of categories and manufacturers. Stored values stay as they are."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0025_product_verbose_names"),
    ]

    operations = [
        migrations.AlterField(
            model_name="category",
            name="meta_title",
            field=models.CharField(blank=True, default="<name>", max_length=100, verbose_name="Meta title"),
        ),
        migrations.AlterField(
            model_name="product",
            name="meta_title",
            field=models.CharField(blank=True, default="<name>", max_length=100, verbose_name="Meta title"),
        ),
    ]

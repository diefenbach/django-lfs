"""A property gets its Google attribute: the schema.org property by which variants differ in the structured data."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0020_back_in_stock_subscription"),
    ]

    operations = [
        migrations.AddField(
            model_name="property",
            name="google_aspect",
            field=models.CharField(
                blank=True,
                choices=[
                    ("", "None"),
                    ("size", "Size"),
                    ("color", "Color"),
                    ("material", "Material"),
                    ("pattern", "Pattern"),
                ],
                default="",
                help_text="What the values of the property are for Google. Variants differ by it in the structured data of the product page; without it the property only names the variant.",
                max_length=20,
                verbose_name="Google attribute",
            ),
        ),
    ]

"""Turn a category variant that names a single variant (its id, a positive number) into ``Default variant`` (-1): the
Variants tab no longer offers single variants. A shop that wants a certain variant shown makes it the default
variant (column Default)."""

from django.db import migrations

CATEGORY_VARIANT_DEFAULT = -1


def single_variants_to_default(apps, schema_editor) -> None:
    """Set ``Default variant`` on every product whose category variant is a variant's id, whether that variant is
    active, inactive or gone."""
    Product = apps.get_model("catalog", "Product")
    Product.objects.filter(category_variant__gt=0).update(category_variant=CATEGORY_VARIANT_DEFAULT)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0027_category_variant_default_cheapest_prices"),
    ]

    operations = [
        migrations.RunPython(single_variants_to_default, migrations.RunPython.noop),
    ]

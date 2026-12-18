"""Join the migrations of LFS 2.0 (Decimal fields, 0024-0025) with those of 1.19 (0024-0029). Both lines change
different fields, so the merge has no operations of its own."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0025_decimal_fields"),
        ("catalog", "0029_product_attachment_title_100"),
    ]

    operations = []

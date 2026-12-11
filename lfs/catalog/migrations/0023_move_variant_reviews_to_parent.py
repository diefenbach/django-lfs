"""Move the reviews of variants to their parent products: reviews of a product with variants belong to the parent,
which rating mails link to and the product page shows. Reviews of deleted products and of variants without a parent
stay where they are."""

from django.db import migrations

# lfs.catalog.settings.VARIANT, frozen here as migrations must not change with the code.
VARIANT = "2"


def move_variant_reviews_to_parent(apps, schema_editor) -> None:
    """Point every review of a variant to the variant's parent."""
    ContentType = apps.get_model("contenttypes", "ContentType")
    Product = apps.get_model("catalog", "Product")
    Review = apps.get_model("reviews", "Review")

    ctype = ContentType.objects.filter(app_label="catalog", model="product").first()
    if ctype is None:
        return

    reviewed_ids = Review.objects.filter(content_type=ctype).values("content_id")
    variants = Product.objects.filter(pk__in=reviewed_ids, sub_type=VARIANT, parent_id__isnull=False).values_list(
        "pk", "parent_id"
    )
    for variant_id, parent_id in variants:
        Review.objects.filter(content_type=ctype, content_id=variant_id).update(content_id=parent_id)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0022_prefill_property_google_aspect"),
        ("reviews", "0002_alter_review_content_type_alter_review_score_and_more"),
    ]

    operations = [
        migrations.RunPython(move_variant_reviews_to_parent, migrations.RunPython.noop),
    ]

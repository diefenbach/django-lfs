"""Preselects the page "versandkosten" as the shop's page with the shipping costs, so that shops whose VAT note
linked to /page/versandkosten keep that link."""

from django.db import migrations


def prefill_shipping_costs_page(apps, schema_editor) -> None:
    """Set the page with the slug "versandkosten", if there is one, for every shop without a shipping costs page."""
    Page = apps.get_model("page", "Page")
    Shop = apps.get_model("core", "Shop")
    page = Page.objects.filter(slug="versandkosten").first()
    if page is not None:
        Shop.objects.filter(shipping_costs_page=None).update(shipping_costs_page=page)


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0011_shop_shipping_costs_page"),
    ]

    operations = [
        migrations.RunPython(prefill_shipping_costs_page, migrations.RunPython.noop),
    ]
